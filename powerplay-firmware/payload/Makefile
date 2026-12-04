# OpenPlay payload. Needs the Arm GNU toolchain (arm-none-eabi-gcc 13.x).
CROSS   ?= arm-none-eabi-
CC      := $(CROSS)gcc
OBJCOPY := $(CROSS)objcopy
NM      := $(CROSS)nm
OUT     ?= ../build

CFLAGS  := -marm -march=armv7-a -mtune=cortex-a7 -mfloat-abi=soft -Os -std=c99 -Wall -Wextra -Werror \
           -ffreestanding -fno-builtin -nostdlib -fno-common -fno-pic \
           -fno-asynchronous-unwind-tables -fno-unwind-tables -fno-exceptions \
           -ffunction-sections -fdata-sections -fno-stack-protector
LDFLAGS := -T link.ld -nostdlib -Wl,--no-warn-rwx-segments -Wl,-Map=$(OUT)/payload.map

SRCS := fx.c looks.c

all: $(OUT)/payload.bin

$(OUT)/payload.elf: $(SRCS) fw_api.h looks.h link.ld | $(OUT)
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $(SRCS) -lgcc
	@# the payload must be self-contained (only static libgcc helpers)
	@! $(NM) -u $@ | grep . || (echo "unresolved symbols above" && false)

$(OUT)/payload.bin: $(OUT)/payload.elf
	$(OBJCOPY) -O binary $< $@
	$(NM) -n $< | grep -E " (T|D|B|R) (op_header|fx_|__payload_end)" > $(OUT)/payload.syms

$(OUT):
	mkdir -p $(OUT)

clean:
	rm -f $(OUT)/payload.*

.PHONY: all clean
