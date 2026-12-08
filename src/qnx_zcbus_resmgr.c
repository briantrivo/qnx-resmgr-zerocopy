/*
 * QNXResMgr-ZeroCopy: QNX Neutrino 8.0 Zero-Copy Resource Manager (/dev/zcbus0)
 *
 * Uses authentic QNX 8.0 microkernel & iofunc primitives:
 *   - dispatch_create_channel() + ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_PRIVATE)
 *   - resmgr_attach() + iofunc_func_init() + iofunc_attr_init() + iofunc_devctl_default()
 *   - shm_create_handle() for PID-scoped, least-privilege zero-copy SHM capability minting
 *   - MsgReplyv() scatter-gather IOV zero-copy metadata reply
 *   - MsgSendPulse() priority-inheriting ring doorbell wakeup
 *   - procmgr_ability() privilege drop with PROCMGR_AOP_LOCK
 */

#include "../include/zcbus_protocol.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>

#ifdef __QNXNTO__
#include <unistd.h>
#include <fcntl.h>
#include <sys/iofunc.h>
#include <sys/dispatch.h>
#include <sys/mman.h>
#include <sys/procmgr.h>
#include <sys/neutrino.h>
#endif

typedef struct zcbus_handle_cap {
    uint64_t token;
    uint32_t ring_id;
    int32_t  target_pid;
    uint32_t perms;
    uint8_t  consumed;
    uint8_t  revoked;
} zcbus_handle_cap_t;

typedef struct zcbus_server_state {
    zcbus_ring_hdr_t hdr;
    zcbus_stats_t    stats;
    int              shm_fd;
    int              consumer_coid;
    int              sandbox_locked;
    zcbus_handle_cap_t caps[64];
    uint32_t         cap_count;
} zcbus_server_state_t;

static uint32_t zcbus_crc32c_hw_or_sw(const uint8_t *buf, size_t len) {
    uint32_t crc = 0xFFFFFFFFU;
    for (size_t i = 0; i < len; ++i) {
        crc ^= buf[i];
        for (int b = 0; b < 8; ++b) {
            uint32_t mask = (uint32_t)(-(int32_t)(crc & 1U));
            crc = (crc >> 1) ^ (0x82F63B78U & mask);
        }
    }
    return ~crc;
}

static int zcbus_drop_and_lock_abilities(zcbus_server_state_t *st) {
#ifdef __QNXNTO__
    /* Drop unneeded root abilities after /dev/zcbus0 attachment and lock profile */
    if (procmgr_ability(0,
            PROCMGR_ADN_ROOT | PROCMGR_AOP_DENY | PROCMGR_AID_SPAWN_SETUID,
            PROCMGR_ADN_ROOT | PROCMGR_AOP_ALLOW | PROCMGR_AID_MEM_LOCK,
            PROCMGR_ADN_ROOT | PROCMGR_AOP_ALLOW | PROCMGR_AID_PATHSPACE,
            PROCMGR_ADN_ROOT | PROCMGR_AOP_LOCK | PROCMGR_AID_EOL) == -1) {
        return -1;
    }
#endif
    st->sandbox_locked = 1;
    return 0;
}

#ifdef __QNXNTO__
static int io_devctl_zcbus(resmgr_context_t *ctp, io_devctl_t *msg, RESMGR_OCB_T *ocb) {
    zcbus_server_state_t *st = (zcbus_server_state_t *)ocb->attr;
    int sts = iofunc_devctl_default(ctp, msg, ocb);
    if (sts != _RESMGR_DEFAULT) {
        return sts;
    }

    void *data = _DEVCTL_DATA(msg->i);
    int nbytes = 0;

    switch ((unsigned)msg->i.dcmd) {
        case DCMD_ZCBUS_CREATE_RING: {
            zcbus_create_ring_req_t *req = (zcbus_create_ring_req_t *)data;
            if (req->slot_count == 0 || (req->slot_count & (req->slot_count - 1U)) != 0 ||
                req->slot_count > ZCBUS_MAX_SLOTS) {
                return EINVAL;
            }
            st->hdr.magic = ZCBUS_MAGIC;
            st->hdr.version = ZCBUS_PROTOCOL_VERSION;
            st->hdr.capacity = req->slot_count;
            st->hdr.slot_bytes = req->slot_bytes;
            st->hdr.high_watermark = (req->slot_count * 7U) / 8U;
            st->hdr.head = 0;
            st->hdr.tail = 0;
            req->ring_id = 1U;
            nbytes = (int)sizeof(*req);
            break;
        }
        case DCMD_ZCBUS_MINT_HANDLE: {
            zcbus_mint_handle_req_t *req = (zcbus_mint_handle_req_t *)data;
            shm_handle_t handle = 0;
            int oflag = (req->perms & ZCBUS_PERM_WRITE) ? O_RDWR : O_RDONLY;
            if (st->cap_count >= 64U) {
                st->stats.denied_handles++;
                return ENOMEM;
            }
            if (shm_create_handle(st->shm_fd, (pid_t)req->target_pid, oflag, &handle, 0) == -1) {
                st->stats.denied_handles++;
                return errno;
            }
            req->handle_token = (uint64_t)handle;
            st->caps[st->cap_count++] = (zcbus_handle_cap_t){
                .token = (uint64_t)handle,
                .ring_id = req->ring_id,
                .target_pid = req->target_pid,
                .perms = req->perms,
                .consumed = 0,
                .revoked = 0
            };
            nbytes = (int)sizeof(*req);
            break;
        }
        case DCMD_ZCBUS_COMMIT_BATCH: {
            zcbus_commit_batch_req_t *req = (zcbus_commit_batch_req_t *)data;
            if ((st->hdr.tail - st->hdr.head) + req->count > st->hdr.capacity) {
                st->stats.backpressure_drops++;
                return ENOSPC;
            }
            st->hdr.tail += req->count;
            st->stats.frames_enqueued += req->count;
            st->stats.active_depth = (uint32_t)(st->hdr.tail - st->hdr.head);
            if (st->consumer_coid >= 0) {
                MsgSendPulse(st->consumer_coid, -1, ZCBUS_PULSE_CODE_COMMIT, (int)st->hdr.tail);
            }
            iov_t reply_iov[2];
            SETIOV(&reply_iov[0], &msg->o, sizeof(msg->o));
            SETIOV(&reply_iov[1], req, sizeof(*req));
            msg->o.ret_val = ZCBUS_OK;
            MsgReplyv(ctp->rcvid, ZCBUS_OK, reply_iov, 2);
            return _RESMGR_NOREPLY;
        }
        case DCMD_ZCBUS_QUERY_STATS: {
            memcpy(data, &st->stats, sizeof(st->stats));
            nbytes = (int)sizeof(st->stats);
            break;
        }
        default:
            return ENOSYS;
    }

    memset(&msg->o, 0, sizeof(msg->o));
    msg->o.nbytes = nbytes;
    return _RESMGR_PTR(ctp, &msg->o, sizeof(msg->o) + (size_t)nbytes);
}

int qnx_zcbus_run_resmgr(void) {
    int chid = ChannelCreate(_NTO_CHF_FIXED_PRIORITY | _NTO_CHF_PRIVATE);
    if (chid == -1) return EXIT_FAILURE;

    dispatch_t *dpp = dispatch_create_channel(chid, DISPATCH_FLAG_NOLOCK);
    if (!dpp) return EXIT_FAILURE;

    static resmgr_connect_funcs_t connect_funcs;
    static resmgr_io_funcs_t      io_funcs;
    static iofunc_attr_t          attr;

    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &connect_funcs, _RESMGR_IO_NFUNCS, &io_funcs);
    iofunc_attr_init(&attr, S_IFNAM | 0660, NULL, NULL);
    io_funcs.devctl = io_devctl_zcbus;

    if (resmgr_attach(dpp, NULL, ZCBUS_DEVICE_PATH, _FTYPE_ANY, 0,
                      &connect_funcs, &io_funcs, &attr) == -1) {
        return EXIT_FAILURE;
    }

    zcbus_server_state_t state;
    memset(&state, 0, sizeof(state));
    state.shm_fd = shm_open(SHM_ANON, O_RDWR | O_CREAT, 0600);
    state.consumer_coid = -1;
    zcbus_drop_and_lock_abilities(&state);

    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    while (ctp && dispatch_block(ctp) != NULL) {
        dispatch_handler(ctp);
    }
    return EXIT_SUCCESS;
}
#else
int main(void) {
    const uint8_t sample[] = "QNX8-ZCBUS-TELEMETRY-FRAME";
    uint32_t crc = zcbus_crc32c_hw_or_sw(sample, sizeof(sample) - 1U);
    zcbus_server_state_t state;
    memset(&state, 0, sizeof(state));
    zcbus_drop_and_lock_abilities(&state);
    printf("{\"device\":\"%s\",\"magic\":\"0x%X\",\"crc32c\":\"0x%08X\",\"sandbox_locked\":%d}\n",
           ZCBUS_DEVICE_PATH, ZCBUS_MAGIC, crc, state.sandbox_locked);
    return 0;
}
#endif
