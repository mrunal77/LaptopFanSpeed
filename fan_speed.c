#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <dirent.h>
#include <unistd.h>

#define SYSFS_HWMON "/sys/class/hwmon"
#define SYSFS_THERMAL "/sys/class/thermal"
#define MAX_PATH 512

int read_sysfs_int(const char *path) {
    FILE *f = fopen(path, "r");
    if (!f) return -1;
    int val;
    if (fscanf(f, "%d", &val) != 1) { fclose(f); return -1; }
    fclose(f);
    return val;
}

void read_sysfs_str(const char *path, char *buf, size_t size) {
    FILE *f = fopen(path, "r");
    if (!f) { buf[0] = '\0'; return; }
    if (!fgets(buf, size, f)) buf[0] = '\0';
    fclose(f);
    size_t len = strlen(buf);
    if (len > 0 && buf[len-1] == '\n') buf[len-1] = '\0';
}

void scan_hwmon_fans(void) {
    DIR *dir = opendir(SYSFS_HWMON);
    if (!dir) return;

    struct dirent *entry;

    while ((entry = readdir(dir)) != NULL) {
        if (strncmp(entry->d_name, "hwmon", 5) != 0)
            continue;

        char name_path[MAX_PATH];
        snprintf(name_path, sizeof(name_path), "%s/%s/name", SYSFS_HWMON, entry->d_name);
        if (access(name_path, F_OK) != 0) continue;
        char name[64] = "";
        read_sysfs_str(name_path, name, sizeof(name));

        for (int i = 1; i <= 4; i++) {
            char fan_input[MAX_PATH], fan_label[MAX_PATH];
            snprintf(fan_input, sizeof(fan_input), "%s/%s/fan%d_input",
                     SYSFS_HWMON, entry->d_name, i);
            snprintf(fan_label, sizeof(fan_label), "%s/%s/fan%d_label",
                     SYSFS_HWMON, entry->d_name, i);

            int speed = read_sysfs_int(fan_input);
            if (speed >= 0) {
                char label[64] = "";
                read_sysfs_str(fan_label, label, sizeof(label));
                if (label[0] == '\0') snprintf(label, sizeof(label), "fan%d", i);
                printf("  %-20s  %5d RPM", label, speed);
                if (name[0] != '\0') printf("  [%s]", name);
                putchar('\n');
            }
        }
    }
    closedir(dir);
}

void scan_thermal_fans(void) {
    DIR *dir = opendir(SYSFS_THERMAL);
    if (!dir) return;

    struct dirent *entry;

    while ((entry = readdir(dir)) != NULL) {
        if (entry->d_type != DT_DIR || strncmp(entry->d_name, "cooling_device", 14) != 0)
            continue;

        char type_path[MAX_PATH], cur_state[MAX_PATH], max_state[MAX_PATH];
        snprintf(type_path, sizeof(type_path), "%s/%s/type",
                 SYSFS_THERMAL, entry->d_name);
        snprintf(cur_state, sizeof(cur_state), "%s/%s/cur_state",
                 SYSFS_THERMAL, entry->d_name);
        snprintf(max_state, sizeof(max_state), "%s/%s/max_state",
                 SYSFS_THERMAL, entry->d_name);

        char type[64] = "";
        read_sysfs_str(type_path, type, sizeof(type));
        if (strcmp(type, "Fan") != 0) continue;

        int cur = read_sysfs_int(cur_state);
        int max = read_sysfs_int(max_state);
        if (cur >= 0 && max > 0) {
            printf("  %-20s  %3d / %-3d  (%d%%)\n",
                   entry->d_name, cur, max, (cur * 100) / max);
        } else if (cur >= 0) {
            printf("  %-20s  %3d / ?\n", entry->d_name, cur);
        }
    }
    closedir(dir);
}

void scan_pwm_fans(void) {
    DIR *dir = opendir(SYSFS_HWMON);
    if (!dir) return;

    struct dirent *entry;

    while ((entry = readdir(dir)) != NULL) {
        if (strncmp(entry->d_name, "hwmon", 5) != 0)
            continue;

        char name_path[MAX_PATH];
        snprintf(name_path, sizeof(name_path), "%s/%s/name", SYSFS_HWMON, entry->d_name);
        if (access(name_path, F_OK) != 0) continue;
        char name[64] = "";
        read_sysfs_str(name_path, name, sizeof(name));

        for (int i = 1; i <= 4; i++) {
            char pwm_path[MAX_PATH], pwm_enable[MAX_PATH], fan_input[MAX_PATH];
            snprintf(pwm_path, sizeof(pwm_path), "%s/%s/pwm%d",
                     SYSFS_HWMON, entry->d_name, i);
            snprintf(pwm_enable, sizeof(pwm_enable), "%s/%s/pwm%d_enable",
                     SYSFS_HWMON, entry->d_name, i);
            snprintf(fan_input, sizeof(fan_input), "%s/%s/fan%d_input",
                     SYSFS_HWMON, entry->d_name, i);

            int pwm = read_sysfs_int(pwm_path);
            if (pwm < 0) continue;

            int pct = (pwm * 100) / 255;
            int enable = read_sysfs_int(pwm_enable);

            printf("  pwm%d       %5d  (%3d%%)", i, pwm, pct);
            if (enable >= 0) printf("  enable=%d", enable);
            int speed = read_sysfs_int(fan_input);
            if (speed >= 0) printf("  -> %d RPM", speed);
            if (name[0] != '\0') printf("  [%s]", name);
            putchar('\n');
        }
    }
    closedir(dir);
}

int main(int argc, char *argv[]) {
    int show_all = 0;
    int continuous = 0;
    int interval = 2;

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "-a") == 0) show_all = 1;
        else if (strcmp(argv[i], "-w") == 0) continuous = 1;
        else if (strcmp(argv[i], "-i") == 0 && i + 1 < argc)
            interval = atoi(argv[++i]);
        else if (strcmp(argv[i], "-h") == 0) {
            printf("Usage: %s [-a] [-w] [-i seconds] [-h]\n", argv[0]);
            printf("  -a        Show PWM control info as well\n");
            printf("  -w        Watch mode (continuous update)\n");
            printf("  -i sec    Refresh interval (default 2s)\n");
            printf("  -h        Show this help\n");
            return 0;
        }
    }

    do {
        if (continuous) {
            printf("\033[2J\033[H");
            fflush(stdout);
        }

        printf("=== Fan Speed Monitor ===\n\n");

        printf("-- RPM Sensors (hwmon) --\n");
        scan_hwmon_fans();
        printf("\n");

        printf("-- Thermal Cooling Devices --\n");
        scan_thermal_fans();
        printf("\n");

        if (show_all) {
            printf("-- PWM Controls --\n");
            scan_pwm_fans();
            printf("\n");
        }

        if (continuous) {
            fflush(stdout);
            sleep(interval);
        }
    } while (continuous);

    return 0;
}
