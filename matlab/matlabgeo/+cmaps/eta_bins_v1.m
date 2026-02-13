function C = eta_bins_v1(breaks, plotcfg, fieldcfg)
%CMAPS.ETA_BINS_V1  Discrete diverging cmap for surface elevation (eta).
%
% PlotType=15 discrete semantics:
%   - breaks are INTERIOR bin edges (length n)
%   - nbins = n+1
%   - returns C as (nbins)-by-4 [zrep R G B] (ONE ROW PER BIN)
%
% Notes:
% - eta can be negative or positive; defaults are symmetric about 0.
% - Default ramp is diverging blue -> white -> red.

    if nargin < 1 || isempty(breaks)
        % Symmetric-ish default breaks for eta (meters), adjust to taste
        breaks = [-10, -5, -2, -1, -0.5, -0.2, -0.1, ...
                   0.1,  0.2, 0.5,  1,   2,   5,  10];
    end

    if ~isnumeric(breaks) || ~isvector(breaks)
        error('breaks must be a numeric vector.');
    end

    breaks = sort(breaks(:));
    n = numel(breaks);
    nbins = n + 1;

    % scale-aware delta for end bins
    if n == 1
        delta = max(1, 0.5*abs(breaks(1)));
    else
        delta = 0.5*min(diff(breaks));
        if ~isfinite(delta) || delta <= 0, delta = 1; end
    end

    % representative z per bin
    zrep = zeros(nbins,1);
    zrep(1) = breaks(1) - delta;
    for k = 2:n
        zrep(k) = 0.5*(breaks(k-1) + breaks(k));
    end
    zrep(nbins) = breaks(end) + delta;

    % Default ramp if not specified
    ramp_ref = "cmaps.ramps.diverging_blue_white_red";

    % Allow JSON override: fieldcfg.colormap.ramp_ref
    if nargin >= 3 && isstruct(fieldcfg) && isfield(fieldcfg,'colormap') ...
            && isfield(fieldcfg.colormap,'ramp_ref') && ~isempty(fieldcfg.colormap.ramp_ref)
        ramp_ref = string(fieldcfg.colormap.ramp_ref);
    end

    % Resolve and call ramp function
    cols = feval(char(ramp_ref), nbins);

    C = [zrep, cols];
end
