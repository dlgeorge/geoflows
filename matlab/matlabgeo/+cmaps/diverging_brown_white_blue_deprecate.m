function cols = diverging_brown_white_blue(n, anchors)
%CMAPS.DIVERGING_BROWN_WHITE_BLUE  n-by-3 RGB diverging ramp:
% brown (neg) -> white (0) -> blue (pos)
%
% Usage:
%   cols = cmaps.diverging_brown_white_blue(n);
%   cols = cmaps.diverging_brown_white_blue(n, anchors);
%
% Inputs:
%   n       : number of colors (>= 3)
%   anchors : optional 3x3 RGB anchors [brown; white; blue]
%
% Output:
%   cols : n-by-3 RGB in [0,1]
%
% Design:
% - Always includes the center white exactly once.
% - For odd n: symmetric counts on both sides.
% - For even n: one more color on the positive side (arbitrary but consistent).

if nargin < 1 || isempty(n)
    error('n is required');
end
if ~isscalar(n) || n < 3 || ~isfinite(n)
    error('n must be a scalar >= 3');
end
n = double(n);

% default anchors
if nargin < 2 || isempty(anchors)
    brown = [0.42, 0.24, 0.10];
    white = [1.00, 1.00, 1.00];
    blue  = [0.10, 0.25, 0.80];
else
    if ~isnumeric(anchors) || ~isequal(size(anchors),[3 3])
        error('anchors must be 3x3 RGB: [brown; white; blue]');
    end
    brown = anchors(1,:);
    white = anchors(2,:);
    blue  = anchors(3,:);
end

% number of colors on each side of the center white
n_neg = floor((n-1)/2);
n_pos = (n-1) - n_neg;

neg = lerp_rows(brown, white, n_neg + 1);  % includes white at end
pos = lerp_rows(white, blue,  n_pos + 1);  % includes white at start

cols = [neg(1:end-1,:); white; pos(2:end,:)];
cols = cols(1:n,:);  % safety
end

% ---- helper ----
function A = lerp_rows(c1, c2, m)
% m-by-3 including both endpoints when m>=2
if m <= 0
    A = zeros(0,3);
    return
end
if m == 1
    A = c1;
    return
end
t = linspace(0,1,m).';
A = (1-t).*c1 + t.*c2;
end
