function hcbar = apply_colorbar(plotcfg, hsurf)
%APPLY_COLORBAR  PlotType=15 custom discrete colorbar for TRUECOLOR surfaces.
%
% PlotType=15 discrete semantics:
%   - meta.breaks are INTERIOR bin edges (length n)
%   - number of bins = n+1
%   - dclaw_resolve_colormap returns C as (n+1)-by-4 [zrep R G B] (one row per BIN)
%
% This function:
%   - Draws a discrete bar from C(:,2:4) directly
%   - Labels bins from meta.breaks (open-ended end bins by default)
%   - Optional separators between bins
%   - Supports:
%       * colorbar placement: auto/manual with gap_to_axes
%       * label placement: auto/manual/off with label gap + font size
%   - Restores map axes so overlays draw correctly

hcbar = [];

% ---- validate inputs ----
if nargin < 1 || ~isstruct(plotcfg), return; end

% active field config (must provide fieldcfg.colorbar for PlotType=15 system)
fieldcfg = [];
try
    fieldcfg = dclaw_get_active_fieldcfg(plotcfg);
catch
    return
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
if ~isempty(breaks) && nbins ~= numel(breaks)+1
    warning('apply_colorbar: nbins=%d but breaks=%d (expected nbins=breaks+1). Labels may be inconsistent.', ...
        nbins, numel(breaks));
end

% ---- remove any previous custom bar ----
try
    old = findall(fig,'Tag','DCLAW_PLOT15_COLORBAR_AX');
    delete(old);
catch
end

% ---- figure sizing info (pixels) ----
set(fig,'Units','pixels');
figpos = get(fig,'Position');  % [x y w h]
fig_w = figpos(3);
fig_h = figpos(4);

% ---- geometry: width + placement ----
wfrac = double(getfield_default(cbcfg,'width_frac',0.02));
wfrac = max(0.006, min(0.25, wfrac));

ax.Units = 'normalized';
axpos = get(ax,'Position'); % normalized

loc = lower(string(getfield_default(cbcfg,'location','eastoutside')));
if contains(loc,"west")
    side = 'left';
else
    side = 'right';
end

pl = getfield_default(cbcfg,'placement',struct());
pl_mode = lower(string(getfield_default(pl,'mode','auto')));

gap_to_axes_frac = compute_gap_to_axes_frac(pl, fig_w);

cbpos = [];
if pl_mode == "manual"
    pos = getfield_default(pl,'position',[]);
    if isempty(pos) || numel(pos) ~= 4
        error('apply_colorbar: placement.mode="manual" requires placement.position=[x y w h].');
    end
    units = lower(string(getfield_default(pl,'units','normalized')));
    pos = double(pos(:)).';

    if units == "pixels"
        % Convert figure-pixel coords -> normalized
        cbpos = [pos(1)/max(fig_w,1), pos(2)/max(fig_h,1), pos(3)/max(fig_w,1), pos(4)/max(fig_h,1)];
    else
        cbpos = pos;
    end
else
    switch char(loc)
        case 'westoutside'
            x0 = axpos(1) - gap_to_axes_frac - wfrac;
        otherwise % eastoutside default
            x0 = axpos(1) + axpos(3) + gap_to_axes_frac;
    end
    pb = plotboxpos(ax, plotcfg);
    cbpos = [x0, pb(2), wfrac, pb(4)];


end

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
        labels = arrayfun(@(k) sprintf('bin %d',k), 1:nbins, 'UniformOutput', false).';
    else
        labels = default_bin_labels_open(breaks, fmt);
    end
end
set(hcbar,'YTickLabel',labels);

% tick styling
tickcfg = getfield_default(cbcfg,'ticks',struct());
tick_side = lower(string(getfield_default(tickcfg,'side','outside')));
if tick_side ~= "outside"
    error('apply_colorbar: ticks.side currently supports only "outside".');
end

if strcmp(side,'right')
    set(hcbar,'YAxisLocation','right');
else
    set(hcbar,'YAxisLocation','left');
end

tfs = getfield_default(tickcfg,'font_size',[]);
if ~isempty(tfs)
    try, set(hcbar,'FontSize',double(tfs)); catch, end
end

% ---- separators ----
sepcfg = getfield_default(cbcfg,'separators',struct());
if logical(getfield_default(sepcfg,'show',true))
    lw = double(getfield_default(sepcfg,'line_width',1.0));
    hold(hcbar,'on');
    for i = 1:nbins-1
        line(hcbar, [0.5 1.5], [i+0.5 i+0.5], 'Color','k','LineWidth',lw);
    end
    hold(hcbar,'off');
end

% ---- label ----
apply_plot15_colorbar_label(hcbar, side, getfield_default(cbcfg,'label',struct()));

% ---- restore map axes ----
try
    set(fig,'CurrentAxes',ax);
    axes(ax);
catch
end

end

% =========================================================================
function apply_plot15_colorbar_label(hcbar, side, labcfg)

if ~isstruct(labcfg)
    error('apply_colorbar: colorbar.label must be a struct.');
end

mode = lower(string(getfield_default(labcfg,'mode','auto')));
if mode == "off"
    try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end
    return
end

txt = char(string(getfield_default(labcfg,'text','')));
if isempty(txt)
    % If label is enabled but empty, treat as off
    try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end
    return
end

lfs = getfield_default(labcfg,'font_size',14);
lfs = double(lfs);

gap_px = double(getfield_default(labcfg,'gap_px',16)); % auto mode only
rot = double(getfield_default(labcfg,'rotation',90));
interp = char(string(getfield_default(labcfg,'interpreter','none')));

try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end

oldUnits = get(hcbar,'Units');
set(hcbar,'Units','pixels');
cbpix = get(hcbar,'Position');   % [x y w h] pixels
ti = get(hcbar,'TightInset');    % [L B R T] pixels

% default horizontal alignment from side
ha = 'left';
if strcmp(side,'left'), ha = 'right'; end

if mode == "manual"
    units = lower(string(getfield_default(labcfg,'units','pixels')));
    pos = getfield_default(labcfg,'position',[]);
    if isempty(pos) || numel(pos) < 2
        error('apply_colorbar: label.mode="manual" requires label.position=[x y].');
    end

    if units == "normalized"
        xpix = double(pos(1)) * cbpix(3);
        ypix = double(pos(2)) * cbpix(4);
    else
        xpix = double(pos(1));
        ypix = double(pos(2));
    end
else
    % auto: outside tick labels + vertically centered
    if strcmp(side,'right')
        xpix = cbpix(3) + ti(3) + gap_px;
        ha = 'left';
    else
        xpix = -ti(1) - gap_px;
        ha = 'right';
    end
    ypix = 0.5 * cbpix(4);
end

ht = text('Parent',hcbar, ...
    'Units','pixels', ...
    'Position',[xpix, ypix, 0], ...
    'String',txt, ...
    'Rotation',rot, ...
    'HorizontalAlignment',ha, ...
    'VerticalAlignment','middle', ...
    'FontSize',lfs, ...
    'Interpreter',interp, ...
    'Clipping','off', ...
    'Tag','DCLAW_PLOT15_CBAR_LABEL');

% Pixel-center text vertically (works for both auto and manual)
drawnow;
try
    ex = get(ht,'Extent'); % [x y w h]
    y_center = ex(2) + 0.5*ex(4);
    dy = ypix - y_center;
    p = get(ht,'Position');
    p(2) = p(2) + dy;
    set(ht,'Position',p);
catch
end

set(hcbar,'Units',oldUnits);

end

% =========================================================================
function gap_frac = compute_gap_to_axes_frac(pl, fig_w)
gap_frac = [];

if ~isstruct(pl)
    error('apply_colorbar: colorbar.placement must be a struct.');
end

gpx = getfield_default(pl,'gap_to_axes_px',[]);
if ~isempty(gpx)
    gap_frac = double(gpx) / max(fig_w,1);
else
    gf = getfield_default(pl,'gap_to_axes_frac',[]);
    if ~isempty(gf)
        gap_frac = double(gf);
    end
end

if isempty(gap_frac)
    gap_frac = 0.006; % default
end

gap_frac = max(0, gap_frac);
end

% =========================================================================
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

% =========================================================================
function pb = plotboxpos(ax, plotcfg)
%PLOTBOXPOS Rendered data box (excluding axis labels) in FIGURE-normalized units.
% Uses plotcfg.extent to get a stable aspect ratio (robust w/ many AMR patches).

if nargin < 1 || isempty(ax), ax = gca; end
if nargin < 2, plotcfg = struct(); end

fig = ancestor(ax,'figure');

% Make sure axes layout is up-to-date before reading InnerPosition
drawnow;

% Save units
oldFigUnits = fig.Units;
oldAxUnits  = ax.Units;

fig.Units = 'normalized';
ax.Units  = 'normalized';

% InnerPosition excludes tick labels / axis labels
ip = ax.InnerPosition;   % [x y w h] in figure-normalized units

% --- desired aspect from JSON extent (preferred) ---
ex = getfield_default(plotcfg,'extent',struct());
if isstruct(ex) && all(isfield(ex,{'xmin','xmax','ymin','ymax'}))
    dx = double(ex.xmax - ex.xmin);
    dy = double(ex.ymax - ex.ymin);
else
    % fallback: axes limits (if extent missing)
    xl = xlim(ax); yl = ylim(ax);
    dx = abs(xl(2) - xl(1));
    dy = abs(yl(2) - yl(1));
end

dx = max(abs(dx), eps);
dy = max(abs(dy), eps);
desired = dx / dy;        % desired width/height for data box

avail = ip(3) / ip(4);

pb = ip;
if avail > desired
    % too wide -> width limited by height
    newW = ip(4) * desired;
    pb(1) = ip(1) + 0.5 * (ip(3) - newW);
    pb(3) = newW;
else
    % too tall -> height limited by width
    newH = ip(3) / desired;
    pb(2) = ip(2) + 0.5 * (ip(4) - newH);
    pb(4) = newH;
end

% Restore units
ax.Units  = oldAxUnits;
fig.Units = oldFigUnits;

end



