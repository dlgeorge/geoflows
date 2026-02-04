function zcolors = mapzcolors_discrete_bins(z, breaks, bin_rgb, varargin)
%MAPZCOLORS_DISCRETE_BINS  Map scalar field -> truecolor using explicit bin edges.
%
% This is the PlotType=15 discrete mapper you want (no griddedInterpolant 'next',
% no clipping-induced duplicate top bin).
%
% Inputs:
%   z        : m-by-n array (or any size) of scalar values (NaN ok)
%   breaks   : nbreaks-by-1 vector of INTERIOR bin edges, ascending
%              e.g. [-0.75 -0.5 -0.25 0.25 0.5 0.75]
%   bin_rgb  : (nbins)-by-3 RGB in [0,1], where nbins = numel(breaks)+1
%
% Bins (default "right-closed"):
%   bin 1: (-inf, breaks(1)]
%   bin k: (breaks(k-1), breaks(k)] for k=2..nbreaks
%   bin end: (breaks(end), +inf)
%
% Name/Value options:
%   'Closed' : 'right' (default) or 'left'
%       - 'right': intervals end-inclusive as above
%       - 'left' : [ -inf, b1), [b1, b2), ..., [bn, +inf )
%
% Output:
%   zcolors : size(z)-by-3 truecolor array suitable for surf(..., zcolors)

p = inputParser;
addParameter(p,'Closed','right',@(s)ischar(s)||isstring(s));
parse(p,varargin{:});
closed = lower(string(p.Results.Closed));

if nargin < 2 || isempty(breaks)
    error('mapzcolors_discrete_bins: breaks must be a non-empty vector.');
end
if ~isnumeric(breaks) || ~isvector(breaks)
    error('mapzcolors_discrete_bins: breaks must be a numeric vector.');
end
breaks = breaks(:);
if any(~isfinite(breaks))
    error('mapzcolors_discrete_bins: breaks must be finite.');
end
if any(diff(breaks) <= 0)
    error('mapzcolors_discrete_bins: breaks must be strictly increasing.');
end

nbins = numel(breaks) + 1;

if nargin < 3 || isempty(bin_rgb)
    error('mapzcolors_discrete_bins: bin_rgb is required.');
end
if ~isnumeric(bin_rgb) || size(bin_rgb,2) ~= 3 || size(bin_rgb,1) ~= nbins
    error('mapzcolors_discrete_bins: bin_rgb must be %d-by-3.', nbins);
end

Z = z;
sz = size(Z);

% bin index array (same shape as Z), NaNs stay NaN
idx = ones(sz);
nanmask = isnan(Z);

switch closed
    case "right"
        % count how many breaks Z is strictly greater than -> (.., ] bins
        % Example: Z=0.8 with breaks ending 0.75 -> idx = nbreaks+1 (top bin)
        for k = 1:numel(breaks)
            idx = idx + (Z > breaks(k));
        end

    case "left"
        % left-closed: count how many breaks Z is >= -> [ , ) bins
        for k = 1:numel(breaks)
            idx = idx + (Z >= breaks(k));
        end

    otherwise
        error('mapzcolors_discrete_bins: Closed must be "right" or "left".');
end

idx(nanmask) = NaN;

% Build truecolor output
zcolors = nan([sz 3]);
for c = 1:3
    tmp = nan(sz);
    m = ~nanmask;
    tmp(m) = bin_rgb(idx(m), c);
    zcolors(:,:,c) = tmp;
end
end
