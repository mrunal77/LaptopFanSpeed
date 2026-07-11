CC = gcc
CFLAGS = -Wall -Wextra -O2
TARGET = fan_speed

all: $(TARGET)

$(TARGET): fan_speed.c
	$(CC) $(CFLAGS) -o $@ $^

clean:
	rm -f $(TARGET)

.PHONY: all clean
