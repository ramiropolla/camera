PROG = analogif

all: $(PROG).hex $(PROG).bin

CC      = avr-gcc
OBJCOPY = avr-objcopy
CFLAGS  = -mmcu=atmega328p -std=c11 -Wall -O2 -ffreestanding -fshort-enums -g
LDFLAGS = -Wl,--relax

%.o: %.c
	$(CC) -o $@ $(CFLAGS) -c $<

$(PROG).elf: $(PROG).o
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $^

$(PROG).hex: $(PROG).elf
	$(OBJCOPY) -j .text -j .data -O ihex $^ $@

$(PROG).bin: $(PROG).elf
	$(OBJCOPY) -j .text -j .data -O binary $^ $@

clean::
	rm -f *~ $(PROG).hex $(PROG).bin $(PROG).elf $(PROG).o

upload: $(PROG).hex
	avrdude -c arduino -p m328p -P /dev/ttyUSB0 -b 115200 -D -V -U flash:w:$(PROG).hex
