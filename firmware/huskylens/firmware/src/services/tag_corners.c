#include "tag_corners.h"

#include <string.h>

static tag_corner_snapshot_t g_snapshot;
static volatile uint32_t g_version;     /* odd while being written */

void tag_corners_publish(const tag_corner_snapshot_t *snapshot)
{
    g_version++;
    g_snapshot = *snapshot;
    g_version++;
}

void tag_corners_read(tag_corner_snapshot_t *snapshot)
{
    for(uint8_t tries = 0U; tries < 4U; tries++)
    {
        uint32_t before = g_version;
        *snapshot = g_snapshot;
        if(!(before & 1U) && before == g_version)
            return;
    }
    memset(snapshot, 0, sizeof(*snapshot));
}
