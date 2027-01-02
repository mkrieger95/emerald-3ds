#include "3ds_input.h"

static uint16_t CircleDirection(int x, int y, uint16_t previous)
{
    unsigned ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
    unsigned threshold = previous ? CTR_CIRCLE_LEAVE : CTR_CIRCLE_ENTER;
    if (ax * ax + ay * ay < threshold * threshold) return 0;
    bool horizontal = ax > ay;
    /* Keep the selected axis near diagonals; opposite sign still changes
     * direction immediately. Positive HID Y points up. */
    if (previous & (CTR_KEY_LEFT | CTR_KEY_RIGHT))
        horizontal = ay <= ax + CTR_CIRCLE_AXIS_HYSTERESIS;
    else if (previous & (CTR_KEY_UP | CTR_KEY_DOWN))
        horizontal = ax > ay + CTR_CIRCLE_AXIS_HYSTERESIS;
    return horizontal ? (x < 0 ? CTR_KEY_LEFT : CTR_KEY_RIGHT)
                      : (y < 0 ? CTR_KEY_DOWN : CTR_KEY_UP);
}

void CtrInput_Update(CtrInput *state, const CtrInputSample *sample)
{
    uint16_t previous = state->held;
    uint16_t buttons = sample->buttons & 0xfff;
    state->physicalDown = buttons & ~state->physicalHeld;
    state->physicalUp = state->physicalHeld & ~buttons;
    state->physicalHeld = buttons;
    for (unsigned i = 0; i < 12; ++i)
        if (state->physicalDown & (1u << i)) ++state->presses[i];
    state->cstickAvailable = sample->cstickAvailable;
    state->cstickX = sample->cstickAvailable ? sample->cstickX : 0;
    state->cstickY = sample->cstickAvailable ? sample->cstickY : 0;
    state->circleX = sample->circleX;
    state->circleY = sample->circleY;
    state->circleDirection = CircleDirection(sample->circleX, sample->circleY, state->circleDirection);
    state->held = buttons & CTR_KEY_GAME;
    /* Explicit D-pad input takes precedence over the stick. This avoids
     * manufacturing a diagonal/opposite pair by combining both sources. */
    if (!(buttons & CTR_KEY_DPAD)) state->held |= state->circleDirection;
    state->down = state->held & ~previous;
    state->up = previous & ~state->held;
    state->touchDown = sample->touchActive && !state->touchActive;
    state->touchUp = state->touchActive && !sample->touchActive;
    state->touchActive = sample->touchActive;
    state->touchX = state->touchActive ? (sample->touchX < 320 ? sample->touchX : 319) : 0;
    state->touchY = state->touchActive ? (sample->touchY < 240 ? sample->touchY : 239) : 0;
    state->touchNormX = state->touchX / 319.0f;
    state->touchNormY = state->touchY / 239.0f;
}

/* The small pressure stick needs a separate deadzone and repeat cadence.
 * Clamp even malformed HID values before arithmetic. */
enum { CSTICK_ENTER = 32, CSTICK_LEAVE = 22, CSTICK_MAX = 128 };
static int NubClamp(int x)
{
    return x < -CSTICK_MAX ? -CSTICK_MAX : x > CSTICK_MAX ? CSTICK_MAX : x;
}
static float NubAxis(int x)
{
    unsigned magnitude = x < 0 ? -x : x;
    if (magnitude <= CSTICK_LEAVE) return 0.0f;
    float v = (float)(magnitude - CSTICK_LEAVE) / (CSTICK_MAX - CSTICK_LEAVE);
    return x < 0 ? -v : v;
}

void CtrCstick_Reset(CtrCstickState *state)
{
    *state = (CtrCstickState){0};
}

uint16_t CtrCstick_Update(CtrCstickState *s, CtrCstickContext context,
                          int x, int y, bool manual, bool ready)
{
    x = NubClamp(x); y = NubClamp(y);
    unsigned ax = x < 0 ? -x : x, ay = y < 0 ? -y : y;
    bool neutral = ax*ax + ay*ay < CSTICK_LEAVE*CSTICK_LEAVE;
    if (s->context != context)
    {
        CtrCstick_Reset(s);
        s->context = context;
        s->armed = neutral;
    }
    s->lookX = s->lookY = 0.0f;
    if (neutral)
    {
        s->armed = true;
        s->direction = 0;
        s->age = 0;
        return 0;
    }
    if (context == CTR_CSTICK_NONE || (manual && context != CTR_CSTICK_LOOK))
    {
        s->armed = false;
        s->direction = 0;
        s->age = 0;
        return 0;
    }
    if (!s->armed) return 0;
    unsigned limit = s->direction ? CSTICK_LEAVE : CSTICK_ENTER;
    if (ax*ax + ay*ay < limit*limit) return 0;
    bool horizontal = ax > ay;
    if (s->direction & (CTR_KEY_LEFT | CTR_KEY_RIGHT)) horizontal = ay <= ax + 8;
    else if (s->direction & (CTR_KEY_UP | CTR_KEY_DOWN)) horizontal = ax > ay + 8;
    uint16_t dir = horizontal ? (x < 0 ? CTR_KEY_LEFT : CTR_KEY_RIGHT)
                              : (y < 0 ? CTR_KEY_DOWN : CTR_KEY_UP);
    if (context == CTR_CSTICK_LOOK)
    {
        s->direction = dir;
        s->lookX = NubAxis(x);
        s->lookY = NubAxis(y);
        return 0; /* never feed the GBA's movement controls */
    }
    bool first = s->direction != dir;
    if (first) { s->direction = dir; s->age = 0; }
    else if (s->age < 60000) ++s->age;
    else s->age = 37;
    /* Send separated pulses, not held keys. List/box handlers retain their
     * normal animation and action rules; busy frames simply miss a pulse. */
    bool pulse = first || (s->age >= 12 && (s->age < 36 ? (s->age - 12)%6 == 0 : (s->age - 36)%4 == 0));
    return ready && pulse ? dir : 0;
}
