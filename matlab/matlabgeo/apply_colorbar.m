function hcbar = apply_colorbar(plotcfg, hsurf)
%APPLY_COLORBAR  PlotType=15 custom discrete colorbar for TRUECOLOR surfaces.
%
% Works with PlotType=15 discrete semantics:
%   - meta.breaks are INTERIOR bin edges (length n)
%   - number of bins = n+1
%   - dclaw_resolve_colormap returns C as (n+1)-by-4 [zrep R G B] (one row per BIN)
%
% This function:
%   - Draws a discrete bar from C(:,2:4) directly (no mapzcolors/griddedInterpolant)
%   - Labels bins from meta.breaks (open-ended end bins by default)
%   - Optional separators between bins
%   - Places label outside tick labels and pixel-centers it vertically
%   - Restores map axes so gauges/overlays draw correctly

hcbar = [];

% ---- validate inputs ----
if nargin < 1 || ~isstruct(plotcfg), return; end

% active field config
fieldcfg = [];
try
    fieldcfg = dclaw_get_active_fieldcfg(plotcfg);
catch
    if isfield(plotcfg,'field') && isstruct(plotcfg.field)
        fieldcfg = plotcfg.field;
    else
        return
    end
end

if ~isstruct(fieldcfg) || ~isfield(fieldcfg,'colorbar') || ~isstruct(fieldcfg.colorbar)
    return
end
cbcfg = fieldcfg.colorbar;
if ~logical(getfield_default(cbcfg,'show',false)), return; end

% ---- determine map axes + figure ----
ax = [];
try
    if nargin >= 2 && ~isempty(hsurf) && isprop(hsurf,'Parent')
        ax = hsurf.Parent;
    end
catch
end
if isempty(ax) || ~ishghandle(ax), ax = gca; end
fig = ancestor(ax,'figure');

% ---- resolve discrete colormap table ----
fieldmeta = struct();
try, fieldmeta = evalin('base','fieldmeta'); catch, end

[C, is_discrete, meta] = dclaw_resolve_colormap(plotcfg, fieldmeta);
if ~(is_discrete && ~isempty(C) && size(C,2)==4)
    return
end

breaks = [];
if isfield(meta,'breaks') && ~isempty(meta.breaks)
    breaks = meta.breaks(:);
end

nbins = size(C,1);
bin_rgb = C(:,2:4);

% sanity: if breaks exist, expect nbins = numel(breaks)+1
if ~isempty(breaks)
    if nbins ~= numel(breaks)+1
        warning('apply_colorbar: nbins=%d but breaks=%d (expected nbins=breaks+1). Labels may be inconsistent.', ...
            nbins, numel(breaks));
    end
end

% ---- remove any previous custom bar ----
try
    old = findall(fig,'Tag','DCLAW_PLOT15_COLORBAR_AX');
    delete(old);
catch
end

% ---- reserve space and place bar in that strip ----
set(fig,'Units','pixels');
figpos = get(fig,'Position');  % [x y w h]
fig_w = figpos(3);

allow_px = 170;
if isfield(plotcfg,'figure') && isstruct(plotcfg.figure) && ...
        isfield(plotcfg.figure,'colorbar_allow_px') && ~isempty(plotcfg.figure.colorbar_allow_px)
    allow_px = double(plotcfg.figure.colorbar_allow_px);
end
allow_frac = allow_px / max(fig_w,1);

wfrac = double(getfield_default(cbcfg,'width_frac',0.02));
wfrac = max(0.006, min(0.25, wfrac));

axpos = get(ax,'Position'); % normalized
loc = lower(string(getfield_default(cbcfg,'location','eastoutside')));

switch char(loc)
    case 'westoutside'
        x0 = axpos(1) - max(0.002, 0.5*(allow_frac - wfrac)) - wfrac;
        side = 'left';
    otherwise % eastoutside default
        x0 = axpos(1) + axpos(3) + max(0.002, 0.5*(allow_frac - wfrac));
        side = 'right';
end
cbpos = [x0, axpos(2), wfrac, axpos(4)];

% ---- draw bar from bin_rgb directly ----
img = reshape(bin_rgb, [nbins, 1, 3]);  % nbins x 1 x 3

hcbar = axes('Parent',fig,'Position',cbpos,'Tag','DCLAW_PLOT15_COLORBAR_AX');
set(hcbar,'Clipping','off','Box','on','Layer','top');
image(hcbar, img);
set(hcbar,'YDir','normal','XTick',[]);

% ---- ticks + tick labels ----
set(hcbar,'YTick',1:nbins);

labels = [];
custom = getfield_default(cbcfg,'ticklabels',[]);
if ~isempty(custom)
    if isstring(custom), custom = cellstr(custom); end
    if iscell(custom) && numel(custom)==nbins
        labels = custom(:);
    end
end

if isempty(labels)
    fmt = '%.3g';
    if isfield(meta,'tick_label_fmt') && ~isempty(meta.tick_label_fmt)
        fmt = meta.tick_label_fmt;
    end
    if isempty(breaks)
        % fallback if no breaks provided
        labels = arrayfun(@(k) sprintf('bin %d',k), 1:nbins, 'UniformOutput', false).';
    else
        labels = default_bin_labels_open(breaks, fmt);  % open-ended end bins
    end
end
set(hcbar,'YTickLabel',labels);

% tick side
tick_side = lower(string(getfield_default(cbcfg,'tick_side','outside')));
if strcmp(tick_side,'outside')
    if strcmp(side,'right')
        set(hcbar,'YAxisLocation','right');
    else
        set(hcbar,'YAxisLocation','left');
    end
end

% tick font size
fs = getfield_default(cbcfg,'font_size',[]);
if ~isempty(fs)
    try, set(hcbar,'FontSize',double(fs)); catch, end
end

% ---- optional separators ----
if logical(getfield_default(cbcfg,'separators',true))
    lw = double(getfield_default(cbcfg,'separator_line_width',1.0));
    hold(hcbar,'on');
    for i = 1:nbins-1
        line(hcbar, [0.5 1.5], [i+0.5 i+0.5], 'Color','k','LineWidth',lw);
    end
    hold(hcbar,'off');
end

% ---- label: outside ticks, pixel-centered vertically ----
lab = char(string(getfield_default(cbcfg,'label','')));
if ~isempty(lab)
    lfs = getfield_default(cbcfg,'label_font_size',[]);
    if isempty(lfs), lfs = fs; end
    if isempty(lfs), lfs = 14; end
    lfs = double(lfs);

    % Increase this to move label farther from tick labels:
    gap_px = double(getfield_default(cbcfg,'label_gap_px',16));

    oldUnits = get(hcbar,'Units');
    set(hcbar,'Units','pixels');
    cbpix = get(hcbar,'Position');   % [x y w h] pixels
    ti = get(hcbar,'TightInset');    % [L B R T] pixels

    if strcmp(side,'right')
        xpix = cbpix(3) + ti(3) + gap_px;
        ha = 'left';
    else
        xpix = -ti(1) - gap_px;
        ha = 'right';
    end
    ypix = 0.5 * cbpix(4);

    try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end

    ht = text('Parent',hcbar, ...
        'Units','pixels', ...
        'Position',[xpix, ypix, 0], ...
        'String',lab, ...
        'Rotation',90, ...
        'HorizontalAlignment',ha, ...
        'VerticalAlignment','middle', ...
        'FontSize',lfs, ...
        'Interpreter','none', ...
        'Clipping','off', ...
        'Tag','DCLAW_PLOT15_CBAR_LABEL');

    drawnow;
    ex = get(ht,'Extent'); % [x y w h]
    y_center = ex(2) + 0.5*ex(4);
    dy = ypix - y_center;
    pos = get(ht,'Position');
    pos(2) = pos(2) + dy;
    set(ht,'Position',pos);

    set(hcbar,'Units',oldUnits);
end

% ---- restore map axes ----
try
    set(fig,'CurrentAxes',ax);
    axes(ax);
catch
end

end

% -------------------------------------------------------------------------
function labels = default_bin_labels_open(breaks, fmt)
dash = char(8211); % en dash
n = numel(breaks);
nbins = n + 1;
labels = cell(nbins,1);
labels{1} = ['< ', sprintf(fmt, breaks(1))];
for k = 2:n
    labels{k} = [sprintf(fmt, breaks(k-1)), dash, sprintf(fmt, breaks(k))];
end
labels{nbins} = ['> ', sprintf(fmt, breaks(n))];
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
