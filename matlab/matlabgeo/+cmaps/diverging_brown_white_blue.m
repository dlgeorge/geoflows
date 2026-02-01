function cols = diverging_brown_white_blue(n)
%CMAPS.DIVERGING_BROWN_WHITE_BLUE  n-by-3 RGB diverging ramp:
% brown (neg) -> white (0) -> blue (pos)

if n < 3
    error('n must be >= 3');
end

% Anchor colors (RGB in [0,1])
brown = [0.42, 0.24, 0.10];
white = [1.00, 1.00, 1.00];
blue  = [0.10, 0.25, 0.80];

% Make it symmetric-ish around center
k0 = ceil(n/2);
k1 = k0 - 1;
k2 = n - k0;

neg = lerp(brown, white, max(k1,1));  % includes white at end
pos = lerp(white, blue, max(k2+1,1)); % includes white at start

cols = [neg(1:k1,:); white; pos(2:end,:)];
cols = cols(1:n,:);  % safety
end

function A = lerp(c1, c2, m)
t = linspace(0,1,m)';
A = (1-t).*c1 + t.*c2;
end
q