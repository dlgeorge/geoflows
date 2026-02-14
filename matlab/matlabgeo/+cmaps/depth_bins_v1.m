function C = depth_bins_v1(breaks, plotcfg, fieldcfg)

%function C = depth_bins_v1(breaks)
%CMAPS.DEPTH_BINS_V1  Discrete sequential cmap for depth h (mq=1).
%
% PlotType=15 discrete semantics:
%   - breaks are INTERIOR bin edges (length n)
%   - nbins = n+1
%   - returns C as (nbins)-by-4 [zrep R G B]

    if nargin < 1 || isempty(breaks)
        breaks = [0.05, 1, 5, 10, 50, 100];
    end

    if ~isnumeric(breaks) || ~isvector(breaks)
        error('breaks must be a numeric vector.');
    end

    breaks = sort(breaks(:));
    if any(~isfinite(breaks)) || any(breaks < 0)
        error('depth breaks must be finite and >= 0.');
    end
    if numel(unique(breaks)) ~= numel(breaks)
        error('breaks must be strictly increasing (no duplicates).');
    end

    n = numel(breaks);
    nbins = n + 1;

    % scale-aware delta for end bins
    if n == 1
        delta = max(1e-6, 0.5*abs(breaks(1)));
    else
        delta = 0.5*min(diff(breaks));
        if ~isfinite(delta) || delta <= 0
            delta = max(1e-6, 0.5*abs(breaks(1)));
        end
    end

    % representative z per bin
    zrep = zeros(nbins,1);
    zrep(1) = breaks(1) - delta;
    for k = 2:n
        zrep(k) = 0.5*(breaks(k-1) + breaks(k));
    end
    zrep(nbins) = breaks(end) + delta;

    % one color per bin
    %cols = cmaps.ramps.blue_white(nbins);
    %cols = cmaps.ramps.earth_white_redbrown(nbins);
    % Default ramp if not specified
    ramp_ref = "cmaps.ramps.earth_white_redbrown";

    % Allow JSON override: fieldcfg.colormap.ramp_ref
    if nargin >= 3 && isstruct(fieldcfg) && isfield(fieldcfg,'colormap') ...
            && isfield(fieldcfg.colormap,'ramp_ref') && ~isempty(fieldcfg.colormap.ramp_ref)
        ramp_ref = string(fieldcfg.colormap.ramp_ref);
    end

    % Resolve and call ramp function
    %fprintf('depth_bins_v1: ramp_ref = "%s"\n', ramp_ref);
    cols = feval(char(ramp_ref), nbins);
    %fprintf('depth_bins_v1: ramp resolved OK, first RGB = [%.3f %.3f %.3f]\n', cols(1,1), cols(1,2), cols(1,3));


    C = [zrep, cols];
end
