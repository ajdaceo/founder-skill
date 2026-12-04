/*
 * OpenPlay - firmware entry points used by the payload.
 *
 * Every address below belongs to the stock ImmersionRC PowerPlay (white)
 * application 0002.0032.0001 (powerplay.bin SHA-256 efea521a...ca6b, loaded at
 * 0x20008000). They are bound in link.ld. The build refuses any other base image.
 * docs/RESEARCH.md says how each one was identified and checked.
 */
#ifndef OPENPLAY_FW_API_H
#define OPENPLAY_FW_API_H

#include <stdint.h>

typedef uint32_t u32;

/* --- File system (AHC FS layer). Return 0 on success. ---------------------- */
/* open(name, strlen(name), mode, strlen(mode), &handle), mode "rb" or "wb" (as at 0x2000cc1c). */
int  fw_fs_open(const char *name, u32 name_len, const char *mode, u32 mode_len, u32 *handle);
int  fw_fs_read(u32 handle, void *buf, u32 size, u32 *got);
int  fw_fs_write(u32 handle, const void *buf, u32 size, u32 *written);
int  fw_fs_close(u32 handle);

/* --- Debug console printf (UART). ------------------------------------------ */
void fw_printf(const char *fmt, ...);

/* --- MStar SCL VIP picture-quality drivers. -------------------------------- */
/* MDrvDecSclVipSetDlcConfig(cfg): 64-point luma curve (DLC). */
int  fw_vip_set_dlc(void *cfg);
/* Writes 9 x s16 to VIP regs 0x1F2C3698.. Stock code passes the global array at
 * 0x204CD034 and only ever sets [0] and [8]. 0x200E8F40 is a veneer to 0x201F4A48. */
void fw_vip_set_matrix(int16_t *m);

/* --- SD mount status byte (printed by the firmware as "Mount Status"); 1 or 2 = mounted.
 * The stock updater waits for this (0x20015B2C) before touching files. */
#define FW_SD_MOUNT_STATUS (*(volatile const uint8_t *)0x20459072)

/* --- Original target of the call we take over at the end of the SD-mount handler. */
void fw_sdmount_tail(void);

#endif
