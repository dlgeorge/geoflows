function C = scaled_excess_pressure_bins_v1(breaks)
%CMAPS.SCALED_EXCESS_PRESSURE_BINS_V1 Discrete diverging cmap for scaled excess pressure.
%
% Usage:
%   C = cmaps.scaled_excess_pressure_bins_v1();        % default breaks
%   C = cmaps.scaled_excess_pressure_bins_v1(breaks);  % user-specified breaks
%
% Returns:
%   C: Nx4 array [break, R, G, B]
%
% Notes:
% - breaks must be a numeric vector, typically increasing, spanning negative..positive.
% - Colors are brown (negative) -> white (0) -> blue (positive).

if nargin < 1 || isempty(breaks)
    breaks = [-2, -1, -0.5, -0.2, -0.1, -0.05, 0, 0.05, 0.1, 0.2, 0.5, 1, 2];
end

if ~isnumeric(breaks) || ~isvector(breaks)
    error('breaks must be a numeric vector.');
end

breaks = breaks(:);
cols   = cmaps.diverging_brown_white_blue(numel(breaks));
C      = [breaks, cols];
end
