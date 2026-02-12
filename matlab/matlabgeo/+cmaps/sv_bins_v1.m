function C = sv_bins_v1(breaks, plotcfg, fieldcfg)
%CMAPS.SV_BINS_V1  Discrete colormap table for sv (0=water -> mud).
%
% PlotType=15 discrete semantics:
%   - breaks are INTERIOR bin edges (length n)
%   - nbins = n+1
%   - returns C as (nbins)-by-4 [zrep R G B] (ONE ROW PER BIN)
%
% Intended meaning:
%   sv = 0          : clear water (blue)
%   sv ~ 0.6+       : mud (brown)
%   Range is [0,1], but typically values > 0.62 are rare.
%   If you want anything >=0.6 to be "most brown", set last break to 0.6 in JSON.
%
% Optional JSON-driven ramp:
%   In your JSON preset:
%     colormap: { ..., "ramp_ref": "cmaps.ramps.water_to_mud", ... }
%
% This function will use that ramp_ref if (plotcfg,fieldcfg) are passed in
% (requires dclaw_resolve_colormap to call cmap_ref with extra args).
%
% Defaults (used only if breaks omitted):
%   breaks = [0.005, 0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.60];

    if nargin < 1 || isempty(breaks)
        breaks = [0.005, 0.02, 0.05, 0.10, 0.20, 0.35, 0.50, 0.60];
    end

    % ---- validate breaks ----
    if ~isnumeric(breaks) || ~isvector(breaks)
        error('sv_bins_v1: breaks must be a numeric vector.');
    end
    breaks = sort(breaks(:));

    if any(~isfinite(breaks))
        error('sv_bins_v1: breaks must be finite.');
    end
    if any(breaks < 0) || any(breaks > 1)
        error('sv_bins_v1: breaks must lie in [0,1].');
    end
    if numel(unique(breaks)) ~= numel(breaks)
        error('sv_bins_v1: breaks must be strictly increasing (no duplicates).');
    end

    n = numel(breaks);
    nbins = n + 1;

    % ---- delta for end bins ----
    if n == 1
        delta = max(1e-6, 0.5*abs(breaks(1)));
    else
        delta = 0.5*min(diff(breaks));
        if ~isfinite(delta) || delta <= 0
            delta = max(1e-6, 0.5*abs(breaks(1)));
        end
    end

    % ---- representative z per bin ----
    zrep = zeros(nbins,1);
    zrep(1) = breaks(1) - delta;   % underflow bin
    for k = 2:n
        zrep(k) = 0.5*(breaks(k-1) + breaks(k));
    end
    zrep(nbins) = breaks(end) + delta; % overflow bin

    % ---- choose ramp (default + optional override) ----
    ramp_ref = "cmaps.ramps.water_to_mud";

    % If dclaw_resolve_colormap passes fieldcfg, allow JSON override:
    if nargin >= 3 && isstruct(fieldcfg) && isfield(fieldcfg,'colormap') ...
            && isfield(fieldcfg.colormap,'ramp_ref') && ~isempty(fieldcfg.colormap.ramp_ref)
        ramp_ref = string(fieldcfg.colormap.ramp_ref);
    end

    % Call ramp
    cols = feval(char(ramp_ref), nbins);

    % Validate ramp output
    if isempty(cols) || ~isnumeric(cols) || size(cols,1) ~= nbins || size(cols,2) ~= 3
        error('sv_bins_v1: ramp "%s" must return (%d)-by-3 RGB.', char(ramp_ref), nbins);
    end

    C = [zrep, cols];
end
