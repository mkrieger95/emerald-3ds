#ifndef CTR_XL_LAYOUT_H
#define CTR_XL_LAYOUT_H
#include <stdbool.h>

/* libctru CFGU_GetSystemModel IDs, including the similarly sized New 2DS XL.
 * No assumption that "New" means XL; failed/unknown queries retain 1:1. */
static inline bool CtrXl_IsLargeModel(unsigned model)
{
    return model == 1 || model == 4 || model == 5;
}

typedef struct { unsigned x, y, width, height; } CtrXlCrop;

/* Preserve the entire original 240x160 GBA area plus some of the existing
 * artwork in its margins; crop only those margins, never letterbox the
 * 400x240 top screen. Title gets a gentler zoom to retain its scenery. */
static inline CtrXlCrop CtrXl_PictureCrop(bool xl, bool title, bool starter)
{
    unsigned w = 400, h = 240;
    if (xl && title) { w = 320; h = 192; }
    else if (xl && starter) { w = 280; h = 168; }
    return (CtrXlCrop){(400-w)/2, (240-h)/2, w, h};
}

enum { CTR_XL_MAP_POPUP_W = 96, CTR_XL_MAP_POPUP_H = 40 };
#define CTR_XL_MAP_POPUP_SCALE 1.5f

/* The upstream map popup is a 10x3 tile window at (1,1), with a one-tile
 * border on all sides. Verify its live window shape before magnifying. */
static inline bool CtrXl_MapNameWindow(unsigned bg, unsigned left, unsigned top,
                                       unsigned width, unsigned height, unsigned palette)
{
    return bg == 0 && left == 1 && top == 1 && width == 10 && height == 3 && palette == 14;
}

/* Conservative protection for another live BG0 window in the enlarged
 * map-sign rectangle (including its border). */
static inline bool CtrXl_MapNameOverlap(unsigned bg, unsigned left, unsigned top,
                                        unsigned width, unsigned height)
{
    if (bg != 0 || !width || !height) return false;
    return left * 8 < (unsigned)(CTR_XL_MAP_POPUP_W * CTR_XL_MAP_POPUP_SCALE) + 8
        && top * 8 < (unsigned)(CTR_XL_MAP_POPUP_H * CTR_XL_MAP_POPUP_SCALE) + 8;
}

/* BG0 VOFS slides the frame through the top edge from 40 lines offscreen.
 * We only enlarge it for this expected range; otherwise compose normally. */
static inline bool CtrXl_MapNameVisible(bool xl, bool popup, unsigned scrollX, unsigned scrollY)
{
    return xl && popup && scrollX == 0 && scrollY < CTR_XL_MAP_POPUP_H;
}
#endif
