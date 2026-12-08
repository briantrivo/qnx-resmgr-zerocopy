#ifndef QNX_ZCBUS_PROTOCOL_H
#define QNX_ZCBUS_PROTOCOL_H

#include <stdint.h>
#include <stddef.h>

#ifdef __QNXNTO__
#include <sys/iomgr.h>
#include <devctl.h>
#include <sys/neutrino.h>
#include <sys/procmgr.h>
#else
/* Host C11 fallback macros matching QNX <devctl.h> bit layout */
#ifndef __DIOF
#define __DIOF(cls, cmd, data) (((uint32_t)(cls) << 24) | ((uint32_t)(cmd) << 16) | ((uint32_t)sizeof(data)))
#define __DIOT(cls, cmd, data) (0x40000000U | ((uint32_t)(cls) << 24) | ((uint32_t)(cmd) << 16) | ((uint32_t)sizeof(data)))
#define __DIOTF(cls, cmd, data) (0xC0000000U | ((uint32_t)(cls) << 24) | ((uint32_t)(cmd) << 16) | ((uint32_t)sizeof(data)))
#endif
#ifndef _DCMD_MISC
#define _DCMD_MISC 0x05U
#endif
#endif

#define ZCBUS_DEVICE_PATH "/dev/zcbus0"
#define ZCBUS_MAGIC 0x5A434238U /* "ZCB8" */
#define ZCBUS_PROTOCOL_VERSION 1U
#define ZCBUS_CACHELINE_BYTES 64U
#define ZCBUS_DEFAULT_SLOTS 64U
#define ZCBUS_MAX_SLOTS 1024U
#define ZCBUS_PULSE_CODE_COMMIT 0x21U

/* Capability flags for shm_create_handle() / shm_open_handle() */
#define ZCBUS_PERM_READ  0x01U
#define ZCBUS_PERM_WRITE 0x02U

typedef enum zcbus_status {
    ZCBUS_OK = 0,
    ZCBUS_ERR_INVALID_ARG = -1,
    ZCBUS_ERR_RING_FULL = -2,
    ZCBUS_ERR_RING_EMPTY = -3,
    ZCBUS_ERR_PERM_DENIED = -4,
    ZCBUS_ERR_HANDLE_REVOKED = -5,
    ZCBUS_ERR_HANDLE_USED = -6,
    ZCBUS_ERR_CRC_MISMATCH = -7
} zcbus_status_t;

typedef struct zcbus_create_ring_req {
    uint32_t slot_count;
    uint32_t slot_bytes;
    uint32_t ring_id;
    uint32_t reserved;
} zcbus_create_ring_req_t;

typedef struct zcbus_mint_handle_req {
    uint32_t ring_id;
    int32_t  target_pid;
    uint32_t perms;
    uint32_t flags;
    uint64_t handle_token; /* Returned shm_handle_t / capability id */
} zcbus_mint_handle_req_t;

typedef struct zcbus_commit_batch_req {
    uint32_t ring_id;
    uint32_t start_slot;
    uint32_t count;
    uint32_t crc32c;
} zcbus_commit_batch_req_t;

typedef struct zcbus_stats {
    uint32_t frames_enqueued;
    uint32_t frames_dequeued;
    uint32_t backpressure_drops;
    uint32_t crc_failures;
    uint32_t denied_handles;
    uint32_t active_depth;
} zcbus_stats_t;

typedef struct zcbus_slot_desc {
    uint64_t offset;
    uint32_t payload_bytes;
    uint32_t crc32c;
    uint64_t seq;
    uint64_t timestamp_ns;
    uint32_t flags;
    uint32_t reserved[9];
} zcbus_slot_desc_t;

#ifdef __QNXNTO__
typedef struct _Alignas(ZCBUS_CACHELINE_BYTES) zcbus_ring_hdr {
#else
typedef struct zcbus_ring_hdr {
#endif
    uint32_t magic;
    uint32_t version;
    uint32_t capacity;
    uint32_t slot_bytes;
    uint64_t head; /* Consumer index */
    uint64_t tail; /* Producer index */
    uint32_t high_watermark;
    uint32_t producer_pid;
    uint32_t consumer_pid;
    uint32_t reserved[7];
} zcbus_ring_hdr_t;

#define DCMD_ZCBUS_CREATE_RING  __DIOTF(_DCMD_MISC, 1, zcbus_create_ring_req_t)
#define DCMD_ZCBUS_MINT_HANDLE  __DIOTF(_DCMD_MISC, 2, zcbus_mint_handle_req_t)
#define DCMD_ZCBUS_COMMIT_BATCH __DIOTF(_DCMD_MISC, 3, zcbus_commit_batch_req_t)
#define DCMD_ZCBUS_QUERY_STATS  __DIOF(_DCMD_MISC, 4, zcbus_stats_t)

#endif /* QNX_ZCBUS_PROTOCOL_H */
