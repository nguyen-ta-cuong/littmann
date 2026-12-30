#import "FYPromoBanner.h"

@implementation FYPromoBanner

- (void)floatAbove:(UIView *)view animated:(BOOL)animated {
    [view addSubview:self];
    if (animated) {
        self.alpha = 0;
        [UIView animateWithDuration:0.25 animations:^{ self.alpha = 1; }];
    }
}

@end
