function [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta)
%DCLAW_RESOLVE_COLORMAP (PlotType=15 clean)
%
% Schema:
%   plotcfg.field.colormap
%
% Returns:
%   C          : Nx4 [z R G B] preferred. Nx3 [R G B] allowed for continuous ramps.
%   is_discrete: logical
%   meta       : struct with breaks + tick_label_fmt

if nargin < 1, plotcfg = struct(); end
if nargin < 2, fieldmeta = struct(); end

meta = struct();
meta.breaks = [];
meta.tick_label_fmt = '%.3g';

% ---- must have plotcfg.field.colormap ----
if ~isstruct(plotcfg) || ~isfield(plotcfg,'field') || ~isstruct(plotcfg.field) || ...
   ~isfield(plotcfg.field,'colormap') || ~isstruct(plotcfg.field.colormap)
    error('dclaw_resolve_colormap: missing plotcfg.field.colormap');
end

cmcfg = plotcfg.field.colormap;

mode = lower(string(getfield_default(cmcfg,'mode','continuous')));
is_discrete = strcmp(mode,'discrete');
if ~is_discrete && ~strcmp(mode,'continuous')
    error('dclaw_resolve_colormap: field.colormap.mode must be "continuous" or "discrete".');
end

if isfield(cmcfg,'tick_label_fmt') && ~isempty(cmcfg.tick_label_fmt)
    meta.tick_label_fmt = char(string(cmcfg.tick_label_fmt));
end

% breaks override precedence:
%   1) plotcfg.field.colormap.breaks (if non-empty)
%   2) fieldmeta.breaks (if non-empty)
breaks = [];
if isfield(cmcfg,'breaks') && ~isempty(cmcfg.breaks)
    breaks = cmcfg.breaks(:);
elseif isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
    breaks = fieldmeta.breaks(:);
end

% validate breaks if present
if ~isempty(breaks)
    if ~isnumeric(breaks) || ~isvector(breaks)
        error('dclaw_resolve_colormap: breaks must be a numeric vector.');
    end
    breaks = double(breaks(:));
    if any(~isfinite(breaks))
        error('dclaw_resolve_colormap: breaks must be finite (no NaN/Inf).');
    end
end
meta.breaks = breaks;

% cmap_ref required (clean system: always specify a cmap_ref)
cmap_ref = string(getfield_default(cmcfg,'cmap_ref',''));
if strlength(cmap_ref) == 0
    error('dclaw_resolve_colormap: field.colormap.cmap_ref is required (e.g. "cmaps.scaled_excess_pressure_bins_v1")');
end

% Call cmap_ref:
if is_discrete && ~isempty(breaks)
    try
        C = feval(char(cmap_ref), breaks);
    catch ME
        error('dclaw_resolve_colormap: cmap_ref "%s" failed with breaks: %s', cmap_ref, ME.message);
    end
else
    try
        C = feval(char(cmap_ref));
    catch ME
        error('dclaw_resolve_colormap: cmap_ref "%s" failed: %s', cmap_ref, ME.message);
    end
end

% Validate shape
if isempty(C) || ~isnumeric(C) || ~(size(C,2)==4 || size(C,2)==3)
    error('dclaw_resolve_colormap: cmap_ref "%s" must return Nx4 [z R G B] or Nx3 [R G B].', cmap_ref);
end

% Discrete rules
if is_discrete
    if size(C,2) ~= 4
        error('dclaw_resolve_colormap: discrete mode requires Nx4 [break R G B].');
    end
    % if breaks provided, enforce exact match
    if ~isempty(breaks)
        if size(C,1) ~= numel(breaks)
            error('dclaw_resolve_colormap: breaks length (%d) must match cmap rows (%d).', numel(breaks), size(C,1));
        end
        C(:,1) = breaks;
    end
end

end


