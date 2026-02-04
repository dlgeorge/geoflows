function [C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta)
% dclaw_resolve_colormap  Resolve colormap for PlotType=15.
%
% Discrete semantics (PlotType=15, PT13-compatible):
%   - "breaks" are INTERIOR bin edges (length n)
%   - discrete colormap tables are n-by-4: [break R G B]
%   - mapzcolors(..., C, 1) creates n+1 bins with open ends.
%
% We keep meta.breaks for labeling and FORCE C(:,1)=breaks for discrete mode.

if nargin < 1, plotcfg = struct(); end
if nargin < 2, fieldmeta = struct(); end

meta = struct('breaks',[],'tick_label_fmt','%.3g');

fieldcfg = dclaw_get_active_fieldcfg(plotcfg);

if ~isfield(fieldcfg,'colormap') || ~isstruct(fieldcfg.colormap)
    error('dclaw_resolve_colormap: active preset missing "colormap"');
end
cmcfg = fieldcfg.colormap;

mode = lower(string(getfield_default(cmcfg,'mode','continuous')));
is_discrete = strcmp(mode,'discrete');

if isfield(cmcfg,'tick_label_fmt') && ~isempty(cmcfg.tick_label_fmt)
    meta.tick_label_fmt = char(string(cmcfg.tick_label_fmt));
end

% breaks precedence:
breaks = [];
if isfield(cmcfg,'breaks') && ~isempty(cmcfg.breaks)
    breaks = cmcfg.breaks(:);
elseif isfield(fieldmeta,'breaks') && ~isempty(fieldmeta.breaks)
    breaks = fieldmeta.breaks(:);
end
meta.breaks = breaks;

cmap_ref = string(getfield_default(cmcfg,'cmap_ref',''));
if strlength(cmap_ref) == 0
    error('dclaw_resolve_colormap: colormap.cmap_ref is required');
end

% Call cmap
if is_discrete && ~isempty(breaks)
    C = feval(char(cmap_ref), breaks);
else
    C = feval(char(cmap_ref));
end

% Validate basic shape
if isempty(C) || ~isnumeric(C) || ~(size(C,2)==4 || size(C,2)==3)
    error('dclaw_resolve_colormap: "%s" must return Nx4 [z R G B] or Nx3 [R G B].', cmap_ref);
end

if is_discrete
    if size(C,2) ~= 4
        error('dclaw_resolve_colormap: discrete mode requires Nx4 [break R G B].');
    end
    if ~isempty(breaks)
        n = numel(breaks);
        if size(C,1) ~= n
            error(['dclaw_resolve_colormap: discrete mode expects cmap rows = numel(breaks).\n' ...
                   '  numel(breaks)=%d but cmap returned %d rows.\n' ...
                   '  Fix cmap to return n-by-4 [break R G B] (one row per break).'], n, size(C,1));
        end
        % Force first column to exactly your breaks (never override with anything else)
        C(:,1) = breaks(:);
    end
end

end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
