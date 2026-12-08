/*
 * QNXResMgr-ZeroCopy Producer/Consumer Client (QNX Neutrino 8.0)
 * Demonstrates zero-copy SHM handle exchange + IOV MsgSendv + Pulse wakeup.
 */

#include "../include/zcbus_protocol.h"
#include <stdio.h>
#include <string.h>

#ifdef __QNXNTO__
#include <fcntl.h>
#include <unistd.h>
#include <sys/mman.h>
#include <sys/neutrino.h>

int zcbus_client_session(size_t frame_bytes) {
    int fd = open(ZCBUS_DEVICE_PATH, O_RDWR);
    if (fd < 0) return -1;

    zcbus_create_ring_req_t ring_req = {
        .slot_count = ZCBUS_DEFAULT_SLOTS,
        .slot_bytes = (uint32_t)frame_bytes,
        .ring_id = 0
    };
    if (devctl(fd, DCMD_ZCBUS_CREATE_RING, &ring_req, sizeof(ring_req), NULL) != 0) {
        close(fd);
        return -1;
    }

    zcbus_mint_handle_req_t handle_req = {
        .ring_id = ring_req.ring_id,
        .target_pid = (int32_t)getpid(),
        .perms = ZCBUS_PERM_READ | ZCBUS_PERM_WRITE
    };
    if (devctl(fd, DCMD_ZCBUS_MINT_HANDLE, &handle_req, sizeof(handle_req), NULL) != 0) {
        close(fd);
        return -1;
    }

    int shm_fd = shm_open_handle((shm_handle_t)handle_req.handle_token, O_RDWR);
    if (shm_fd < 0) {
        close(fd);
        return -1;
    }

    size_t total_map = sizeof(zcbus_ring_hdr_t) + (size_t)ring_req.slot_count * (sizeof(zcbus_slot_desc_t) + frame_bytes);
    void *region = mmap(NULL, total_map, PROT_READ | PROT_WRITE, MAP_SHARED, shm_fd, 0);
    if (region == MAP_FAILED) {
        close(shm_fd);
        close(fd);
        return -1;
    }

    /* Scatter-gather metadata commit via MsgSendv + pulse wait */
    zcbus_commit_batch_req_t commit_req = { .ring_id = ring_req.ring_id, .start_slot = 0, .count = 1 };
    iov_t sv[1];
    SETIOV(&sv[0], &commit_req, sizeof(commit_req));
    (void)MsgSendv(fd, sv, 1, sv, 1);

    struct _pulse pulse;
    int chid = ChannelCreate(_NTO_CHF_PRIVATE);
    if (chid >= 0) {
        (void)MsgReceivePulse(chid, &pulse, sizeof(pulse), NULL);
        ChannelDestroy(chid);
    }

    munmap(region, total_map);
    close(shm_fd);
    close(fd);
    return 0;
}
#endif
