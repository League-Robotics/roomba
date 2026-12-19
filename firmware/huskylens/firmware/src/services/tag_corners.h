#ifndef HK_TAG_CORNERS_H
#define HK_TAG_CORNERS_H

#include <stdint.h>

/* The newest AprilTag scan with each tag's four corners, for the external link
 * (GET_TAGS). Corners are in sensor pixels times TAG_CORNER_UNITS, in the
 * detector's own order. */
#define TAG_CORNER_MAX 6U
#define TAG_CORNER_UNITS 32

typedef struct
{
    uint16_t id;
    uint8_t hamming;
    uint16_t confidence;
    int16_t corners[4][2];
} tag_corner_item_t;

typedef struct
{
    uint32_t scan;      /* counts scans, with or without tags */
    uint16_t width;
    uint16_t height;
    uint8_t count;
    tag_corner_item_t items[TAG_CORNER_MAX];
} tag_corner_snapshot_t;

void tag_corners_publish(const tag_corner_snapshot_t *snapshot);
void tag_corners_read(tag_corner_snapshot_t *snapshot);

#endif
