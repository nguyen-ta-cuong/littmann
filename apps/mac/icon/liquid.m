// Draws the stethoscope of the icon as a glossy liquid, in the manner of the one on https://blood-lang.org:
// red dots on black that grow with the light until they touch, an edge that melts to cream where the lamp
// is, and a red rim on the other side. From this folder, in two seconds:
//
//   clang -O3 -ffast-math -fobjc-arc liquid.m -framework Foundation -framework ImageIO \
//     -framework CoreGraphics -o /tmp/liquid && /tmp/liquid stethoscope.svg ../AppIcon.icon/Assets
//
// It writes `liquid.png`, and `liquid-tinted.png` in grays for the styles where macOS picks the color. The
// other layers of the icon are drawings, and `icon.json` puts all of them together.
#import <CoreGraphics/CoreGraphics.h>
#import <Foundation/Foundation.h>
#import <ImageIO/ImageIO.h>

// All lengths are points of the icon, which is SIZE wide. It is worked out in 2 by 2 samples for each.
enum { SIZE = 1024, N = 2 * SIZE };

// Where the outline goes: smaller by SCALE around the middle, moved, and thicker by GROW on every side.
static const float SCALE = 0.97f, MOVE_X = -6, MOVE_Y = 2, GROW = 3;
// How uneven it is, and how far its lower edge sags around SAG_X.
static const float WOBBLE = 4, SAG = 24, SAG_X = 590, SAG_WIDTH = 130;
// What it let go of: x, y and radius of each drop, and how far above its middle the tip is.
static const float DROPS[][4] = { { 722, 296, 46, 112 }, { 850, 418, 20, 0 }, { 604, 186, 15, 0 }, { 906, 258, 11, 0 } };

static const float DOT = 6.4f;                             // from one dot to the next
static const float BODY = 0.22f, LIT = 0.95f;              // light in the middle, and toward the lamp
static const float GLINT = 0.33f, SHINE = 0.58f, RIM = 0.70f; // where across the tube: 0 is its crest, 1 its edge
static const float LAMP_X = -0.69f, LAMP_Y = -0.72f;       // the way to the lamp

typedef struct { float r, g, b; } Color;
static const Color DARK = { .055f, .028f, .032f }, RED = { .862f, .118f, .200f }, HOT = { .945f, .125f, .165f };
static const Color PINK = { .955f, .500f, .530f }, CREAM = { .965f, .930f, .890f };

typedef struct { float x, y; } Spot;
static Spot *ends;                                        // two for each piece of the outline
static int pieces;
static float field[N * N], relief[N * N];                  // how far outside (inside is less than 0), how high

static float clamp(float x) { return x < 0 ? 0 : x > 1 ? 1 : x; }
static float ease(float from, float to, float x) { float t = clamp((x - from) / (to - from)); return t * t * (3 - 2 * t); }
static float mix(float a, float b, float t) { return a + (b - a) * t; }
static Color blend(Color a, Color b, float t) { return (Color){ mix(a.r, b.r, t), mix(a.g, b.g, t), mix(a.b, b.b, t) }; }

// The same numbers for the same places, always.
static float chance(int x, int y, int kind) {
    unsigned n = ((unsigned)x + 7919u * kind) * 374761393u + ((unsigned)y + 104729u * kind) * 668265263u;
    n = (n ^ (n >> 13)) * 1274126177u;
    return ((n ^ (n >> 16)) & 0xffffff) / 16777216.0f;
}

// Slow waves between -1 and 1.
static float waves(float x, float y, int kind) {
    int i = (int)floorf(x), j = (int)floorf(y);
    float u = ease(0, 1, x - i), v = ease(0, 1, y - j);
    return 2 * mix(mix(chance(i, j, kind), chance(i + 1, j, kind), u), mix(chance(i, j + 1, kind), chance(i + 1, j + 1, kind), u), v) - 1;
}

static void piece(Spot a, Spot b) {
    static int room;
    if (pieces == room) ends = realloc(ends, 2 * (room = room ? 2 * room : 1024) * sizeof(Spot));
    ends[2 * pieces] = a;
    ends[2 * pieces++ + 1] = b;
}

// The `d` of the one path in the drawing, which has nothing but M, L, C and Z in it.
static BOOL read_outline(NSString *file) {
    NSString *svg = [NSString stringWithContentsOfFile:file encoding:NSUTF8StringEncoding error:nil];
    NSRange from = [svg rangeOfString:@" d=\""];
    if (!svg || from.location == NSNotFound) return NO;
    NSString *d = [svg substringFromIndex:NSMaxRange(from)];
    NSScanner *scan = [NSScanner scannerWithString:[d substringToIndex:[d rangeOfString:@"\""].location]];
    scan.charactersToBeSkipped = [NSCharacterSet characterSetWithCharactersInString:@" ,\n"];
    NSCharacterSet *letters = [NSCharacterSet characterSetWithCharactersInString:@"MLCZ"];
    Spot (^next)(void) = ^{
        double x = 0, y = 0;
        [scan scanDouble:&x];
        [scan scanDouble:&y];
        const double half = SIZE / 2;
        return (Spot){ (x - half) * SCALE + half + MOVE_X, (y - half) * SCALE + half + MOVE_Y };
    };
    Spot at = { 0, 0 }, start = at;
    unichar what = 0;
    while (!scan.atEnd) {
        NSString *word = nil;
        if ([scan scanCharactersFromSet:letters intoString:&word]) what = [word characterAtIndex:word.length - 1];
        if (what == 'M') {
            at = start = next();
            what = 'L';
        } else if (what == 'L') {
            Spot to = next();
            piece(at, to);
            at = to;
        } else if (what == 'C') {
            Spot a = next(), b = next(), to = next(), last = at;
            for (int i = 1; i <= 6; i++) {
                float t = i / 6.0f, u = 1 - t, p = u * u * u, q = 3 * u * u * t, r = 3 * u * t * t, s = t * t * t;
                Spot now = { p * at.x + q * a.x + r * b.x + s * to.x, p * at.y + q * a.y + r * b.y + s * to.y };
                piece(last, now);
                last = now;
            }
            at = to;
        } else if (what == 'Z') {
            piece(at, start);
            at = start;
            what = 0;
        } else return NO;
    }
    return pieces > 0;
}

// How far each sample is from the outline, as long as that is less than FAR, and on which side of it.
static void measure(void) {
    enum { FAR = 60 };
    dispatch_apply(N, DISPATCH_APPLY_AUTO, ^(size_t row) {
        float y = (row + .5f) / 2, cross[64], *out = field + row * N;
        int crossings = 0;
        for (int i = 0; i < N; i++) out[i] = FAR;
        for (int k = 0; k < pieces; k++) {
            Spot a = ends[2 * k], b = ends[2 * k + 1];
            if (y < fminf(a.y, b.y) - FAR || y > fmaxf(a.y, b.y) + FAR) continue;
            if ((a.y <= y) != (b.y <= y) && crossings < 64) cross[crossings++] = a.x + (y - a.y) / (b.y - a.y) * (b.x - a.x);
            float dx = b.x - a.x, dy = b.y - a.y, square = dx * dx + dy * dy;
            int first = fmaxf(2 * (fminf(a.x, b.x) - FAR), 0), last = fminf(2 * (fmaxf(a.x, b.x) + FAR), N - 1);
            for (int i = first; i <= last; i++) {
                float x = (i + .5f) / 2, t = square > 0 ? clamp(((x - a.x) * dx + (y - a.y) * dy) / square) : 0;
                out[i] = fminf(out[i], hypotf(x - a.x - t * dx, y - a.y - t * dy));
            }
        }
        for (int i = 0; i < N; i++) {
            int left = 0;
            for (int k = 0; k < crossings; k++) left += cross[k] < (i + .5f) / 2;
            if (left & 1) out[i] = -out[i];
        }
    });
}

// How far a point is from a drop: a circle and, above it, the two lines from its tip that touch it.
static float from_drop(float x, float y, const float *drop) {
    float dx = fabsf(x - drop[0]), dy = y - drop[1], radius = drop[2], tail = drop[3];
    if (tail <= radius) return hypotf(dx, dy) - radius;
    float s = radius / tail, c = sqrtf(1 - s * s), below = dy + tail, along = dx * s + below * c;
    if (along <= 0) return hypotf(dx, below) - 4;
    return (along < tail * c ? dx * c - below * s : hypotf(dx, dy) - radius) - 4;
}

// What makes a drawing a liquid: it is nowhere quite even, it sags, and it lets go of drops.
static void loosen(void) {
    float *even = malloc(sizeof field);
    memcpy(even, field, sizeof field);
    dispatch_apply(N, DISPATCH_APPLY_AUTO, ^(size_t row) {
        float y = (row + .5f) / 2;
        for (int i = 0; i < N; i++) {
            float x = (i + .5f) / 2, off = (x - SAG_X) / SAG_WIDTH;
            float from = row - 2 * SAG * expf(-off * off) * ease(808, 866, y);
            int above = (int)from;
            float e = mix(even[above * N + i], even[MIN(above + 1, N - 1) * N + i], from - above);
            e -= GROW + WOBBLE * (.7f * waves(x / 150, y / 150, 3) + .3f * waves(x / 70, y / 70, 5));
            for (int k = 0; k < sizeof DROPS / sizeof *DROPS; k++) e = fminf(e, from_drop(x, y, DROPS[k]));
            field[row * N + i] = e;
        }
    });
    free(even);
}

// Surface tension: a skin that is held at the outline and bends the same everywhere. First roughly on every
// eighth sample, then on more and more of them.
static void inflate(void) {
    for (int step = 8; step > 0; step /= 2) {
        int side = N / step;
        for (int turn = 0; turn < 2 * 90; turn++) dispatch_apply(side - 2, DISPATCH_APPLY_AUTO, ^(size_t r) {
            int j = (int)r + 1;
            for (int i = 1 + ((j + turn) & 1); i < side - 1; i += 2) {
                int at = (j * N + i) * step;
                if (field[at] >= 0) continue;
                float around = relief[at - step] + relief[at + step] + relief[at - step * N] + relief[at + step * N];
                relief[at] += 1.9f * ((around + step * step) / 4 - relief[at]);
            }
        });
        if (step == 1) return;
        int half = step / 2;
        for (int j = 0; j + step < N; j += half) for (int i = 0; i + step < N; i += half) {
            int u = i % step, v = j % step, at = j * N + i;
            if (!u && !v) continue;
            int a = (j - v) * N + i - u, b = a + (u ? step : 0), c = a + (v ? step * N : 0);
            relief[at] = field[at] < 0 ? (relief[a] + relief[b] + relief[c] + relief[b + c - a]) / 4 : 0;
        }
    }
}

// How far a sample is from the middle of the next dot. The dots stand in rows, though not like soldiers.
static float from_dot(int x, int y) {
    float wide = 2 * DOT, high = wide * .866f, best = N;
    int row = (int)floorf(y / high);
    for (int j = row - 1; j <= row + 2; j++) {
        float shift = j & 1 ? .5f : 0;
        int column = (int)floorf(x / wide - shift);
        for (int i = column - 1; i <= column + 2; i++) {
            float dx = x - (i + shift + (chance(i, j, 11) - .5f) * .3f) * wide, dy = y - (j + (chance(i, j, 13) - .5f) * .3f) * high;
            best = fminf(best, hypotf(dx, dy) * (1 + (chance(i, j, 17) - .5f) * .3f));
        }
    }
    return best;
}

static Color shade(int x, int y) {
    const float *at = relief + y * N + x;
    float nx = (at[-1] - at[1]) / 2, ny = (at[-N] - at[N]) / 2, nz = sqrtf(fmaxf(2 * *at, 0));
    float slope = hypotf(nx, ny) + 1e-6f, flat = slope / hypotf(slope, nz);
    // `flat` says where across the tube this is, 0 on its crest and 1 at its edge, `to` whether it faces the lamp.
    float to = (nx * LAMP_X + ny * LAMP_Y) / slope, lit = ease(.05f, .80f, to), low = ease(.12f, .80f, -to);
    float light = BODY + .05f * (1 - flat) + LIT * lit * ease(.12f, .66f, flat) + 1.05f * low * ease(RIM, .93f, flat);
    light *= 1 - .45f * low * ease(.12f, .5f, flat) * (1 - ease(RIM, .88f, flat));
    // A dot grows with the light. Where they touch they are one, and at the very edge there is always red.
    float red = ease(1.3f, -1.3f, from_dot(x, y) - 2 * DOT * .72f * sqrtf(light));
    red = fmaxf(red, fmaxf(ease(.66f, .90f, light), .62f * ease(.90f, .97f, flat)));
    Color color = blend(DARK, blend(RED, HOT, low * ease(RIM, .85f, flat)), red);
    // The lamp: around the glint, at the edge, the glint itself, and what comes through to the other side.
    float beside = fabsf(flat - GLINT);
    color = blend(color, PINK, .30f * ease(.26f, 0, beside) * ease(.55f, .95f, to));
    color = blend(color, PINK, .92f * lit * ease(.52f, .82f, flat));
    color = blend(color, CREAM, ease(.25f, .85f, to) * ease(.70f, .97f, flat));
    color = blend(color, CREAM, ease(.085f, .045f, beside) * ease(.62f, .90f, to));
    return blend(color, PINK, .60f * ease(.085f, .03f, fabsf(flat - SHINE)) * ease(.72f, .96f, -to));
}

// Where macOS gives the icon one color, only the light in it counts, so there red has to be light.
static Color gray(Color c) {
    float w = .10f + .62f * ease(0, .86f, (c.r - DARK.r) / (1 - DARK.r)) + .28f * ease(.12f, .85f, c.g);
    return (Color){ w, w, w };
}

static BOOL write_picture(NSString *file, BOOL tinted) {
    static unsigned char bytes[SIZE * SIZE * 4];
    dispatch_apply(SIZE, DISPATCH_APPLY_AUTO, ^(size_t row) {
        for (int i = 0; i < SIZE; i++) {
            float sum[4] = { 0, 0, 0, 0 };
            for (int k = 0; k < 4; k++) {
                int x = 2 * i + (k & 1), y = 2 * (int)row + (k >> 1);
                float cover = ease(.55f, -.55f, field[y * N + x]);
                if (cover <= 0 || x < 1 || y < 1 || x > N - 2 || y > N - 2) continue;
                Color c = shade(x, y);
                if (tinted) c = gray(c);
                sum[0] += c.r * cover, sum[1] += c.g * cover, sum[2] += c.b * cover, sum[3] += cover;
            }
            for (int k = 0; k < 4; k++) bytes[(row * SIZE + i) * 4 + k] = (unsigned char)lroundf(clamp(sum[k] / 4) * 255);
        }
    });
    CGColorSpaceRef space = CGColorSpaceCreateWithName(kCGColorSpaceSRGB);
    CGContextRef context = CGBitmapContextCreate(bytes, SIZE, SIZE, 8, SIZE * 4, space, (CGBitmapInfo)kCGImageAlphaPremultipliedLast);
    CGImageRef image = CGBitmapContextCreateImage(context);
    CGImageDestinationRef out = CGImageDestinationCreateWithURL((__bridge CFURLRef)[NSURL fileURLWithPath:file], CFSTR("public.png"), 1, NULL);
    if (!out) return NO;
    CGImageDestinationAddImage(out, image, NULL);
    return CGImageDestinationFinalize(out);
}

int main(int count, char **words) {
    @autoreleasepool {
        if (count != 3 || !read_outline(@(words[1]))) return fprintf(stderr, "usage: liquid OUTLINE.svg FOLDER\n"), 2;
        measure();
        loosen();
        inflate();
        NSString *folder = @(words[2]);
        BOOL done = write_picture([folder stringByAppendingPathComponent:@"liquid.png"], NO)
            && write_picture([folder stringByAppendingPathComponent:@"liquid-tinted.png"], YES);
        return done ? 0 : (perror(words[2]), 1);
    }
}
