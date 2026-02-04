function C = scaled_excess_pressure_bins_v1(breaks)
%CMAPS.SCALED_EXCESS_PRESSURE_BINS_V1  Break-colored diverging cmap.
%
% For PlotType=15 discrete with mapzcolors(..., C, 1):
%   - breaks are INTERIOR bin edges (length n)
%   - THIS returns n-by-4: [break R G B]
%   - mapzcolors assigns color of the *upper break* to each interior bin,
%     and usually uses the last break's color for the top open bin.
%
% Design:
%   - the bin (-0.25, 0.25) is white by making the *first positive break*
%     (0.25) white.
%   - negative break colors ramp brown -> white
%   - positive break colors ramp white -> blue

if nargin < 1 || isempty(breaks)
    breaks = [-0.75, -0.5, -0.25, 0.25, 0.5, 0.75];
end

if ~isnumeric(breaks) || ~isvector(breaks)
    error('breaks must be a numeric vector.');
end

breaks = sort(breaks(:));
n = numel(breaks);

% anchors
brown = [0.42, 0.24, 0.10];
white = [1.00, 1.00, 1.00];
blue  = [0.10, 0.25, 0.80];

% index of first strictly-positive break (this break colors the bin that crosses 0)
ip = find(breaks > 0, 1, 'first');
if isempty(ip)
    % all nonpositive: just ramp brown->white across all breaks
    cols = lerp_rows(brown, white, n);
else
    % negative side includes ip (ends at white)
    cols = zeros(n,3);

    % ramp brown -> white over breaks(1:ip)
    cols(1:ip,:) = lerp_rows(brown, white, ip);

    % ramp white -> blue over breaks(ip:n)
    if ip < n
        cols(ip:n,:) = lerp_rows(white, blue, n - ip + 1);
    end

    % ensure exactly white at ip
    cols(ip,:) = white;
end

C = [breaks, cols];
end

function A = lerp_rows(c1, c2, m)
if m <= 0
    A = zeros(0,3);
    return
end
if m == 1
    A = c2;   % for a single breakpoint, prefer the "upper" color
    return
end
t = linspace(0,1,m).';
A = (1-t).*c1 + t.*c2;
end
