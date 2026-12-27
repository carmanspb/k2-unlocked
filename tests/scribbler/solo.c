/* Bridge the host PTY to Scribbler's RS-485 boards without attaching a CFS. */
#define main scribbler_test_main
#include "t113_rs485.c"
#undef main
#include <time.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    if (argc != 2)
        return 2;
    int fd = atoi(argv[1]);
    char line[512];
    while (fgets(line, sizeof(line), stdin)) {
        line[strcspn(line, "\r\n")] = 0;
        if (!rs485_describe(&boards, line))
            return 2;
    }
    unsigned char buf[512];
    int have = 0;
    for (;;) {
        int n = read(fd, buf + have, sizeof(buf) - have);
        if (n <= 0)
            return 1;
        have += n;
        while (have) {
            int skip = 0;
            int len = rs485_next_frame(buf, have, &skip);
            if (len) {
                struct timespec ts;
                clock_gettime(CLOCK_MONOTONIC, &ts);
                int64_t now = ts.tv_sec * 1000000000LL + ts.tv_nsec;
                Rs485Frame replies[RS485_REPLIES_MAX];
                int count = rs485_frame_answer(&boards, now, buf + skip, len, replies);
                for (int i = 0; i < count; i++) {
                    usleep(replies[i].delay / 1000);
                    if (write(fd, replies[i].data, replies[i].len) != replies[i].len)
                        return 1;
                }
            }
            have -= skip + len;
            memmove(buf, buf + skip + len, have);
            if (!len)
                break;
        }
    }
}
