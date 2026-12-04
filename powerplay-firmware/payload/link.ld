/*
 * OpenPlay payload linker script.
 *
 * The payload lives in the unused gap between the end of the stock application
 * image (0x20450D14) and the start of its zero-initialised RAM (0x20458000).
 * The IPL copies it from NOR when the APP stage header's block count is raised
 * (tools/build.py does this). Nothing in the stock firmware references this
 * range.
 */
ENTRY(op_header)

PAYLOAD_BASE = 0x20450D40;   /* 0x20450D14 rounded up, with a margin */
PAYLOAD_END  = 0x20458000;   /* first byte of stock BSS: hard limit */

/* Firmware entry points (stock 0002.0032.0001). */
fw_fs_open         = 0x20012D58;
fw_fs_read         = 0x20012AEC;
fw_fs_close        = 0x20012AE8;
fw_fs_write        = 0x20012B04;
fw_menu_get        = 0x2005B44C;
fw_printf          = 0x201ACF90;
fw_vip_set_dlc     = 0x200E893C;
fw_vip_set_matrix  = 0x200E8F40;
fw_sdmount_tail    = 0x2006811C;

MEMORY
{
    CAVE (rwx) : ORIGIN = 0x20450D40, LENGTH = 0x20458000 - 0x20450D40
}

SECTIONS
{
    .text : {
        KEEP(*(.text.entry))
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(4);
    } > CAVE
    /* .bss is merged into .data so the image carries explicit zero bytes:
     * nothing in the stock start-up code clears this range. */
    .data : {
        *(.data .data.*)
        __bss_start = .;
        *(.bss .bss.* COMMON)
        . = ALIGN(4);
        __bss_end = .;
        __payload_end = .;
    } > CAVE
    /DISCARD/ : { *(.ARM.exidx*) *(.ARM.attributes) *(.comment) }
}

ASSERT(__payload_end <= PAYLOAD_END, "payload overflows the code cave")
