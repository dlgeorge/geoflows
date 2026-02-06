function hcbar = apply_colorbar(plotcfg, hsurf, ax_ref)
%APPLY_COLORBAR  PlotType=15 custom discrete colorbar for TRUECOLOR surfaces.
%
% Recommended call (after mapview_cfg):
%   ax = gca;
%   hsurf = evalin('base','hsurf');
%   apply_colorbar(plotcfg, hsurf, ax);

hcbar = [];
if nargin < 1 || ~isstruct(plotcfg), return; end

% ---- get active field config + colorbar config ----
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

% ---- figure (define FIRST!) ----
fig = gcf;

% ---- choose reference axes robustly ----
ax = [];
if nargin >= 3 && ~isempty(ax_ref) && ishghandle(ax_ref)
    ax = ax_ref;
else
    ax = pick_main_axes(fig, plotcfg);
    if isempty(ax) || ~ishghandle(ax)
        try, ax = gca; catch, ax = []; end
    end
end
if isempty(ax) || ~ishghandle(ax), return; end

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

% ---- bar width ----
wfrac = double(getfield_default(cbcfg,'width_frac',0.02));
wfrac = max(0.006, min(0.25, wfrac));

% ---- location / side ----
loc = lower(string(getfield_default(cbcfg,'location','eastoutside')));
if contains(loc,"west")
    side = 'left';
else
    side = 'right';
end

% ---- placement config ----
pl = getfield_default(cbcfg,'placement',struct());
pl_mode = lower(string(getfield_default(pl,'mode','auto')));

gap_to_axes_frac = compute_gap_to_axes_frac(pl, fig_w);

% ---- compute cb position ----
if pl_mode == "manual"
    pos = getfield_default(pl,'position',[]);
    if isempty(pos) || numel(pos) ~= 4
        error('apply_colorbar: placement.mode="manual" requires placement.position=[x y w h].');
    end
    units = lower(string(getfield_default(pl,'units','normalized')));
    pos = double(pos(:)).';
    if units == "pixels"
        cbpos = [pos(1)/max(fig_w,1), pos(2)/max(fig_h,1), pos(3)/max(fig_w,1), pos(4)/max(fig_h,1)];
    else
        cbpos = pos;
    end

else
    % AUTO placement:
    %  - X from the axes box (normalized)
    %  - Y/H from the rendered DATA plotbox (pixels -> normalized)

    drawnow; % ensure xlim/ylim/aspect are settled

    % X placement from axes box
    ax.Units = 'normalized';
    ap = ax.Position;

    switch char(loc)
        case 'westoutside'
            x0 = ap(1) - gap_to_axes_frac - wfrac;
        otherwise % eastoutside
            x0 = ap(1) + ap(3) + gap_to_axes_frac;
    end

    % Y/H from rendered plotbox in FIGURE pixels
    pbpix = plotboxpos_pixels(ax);  % [x y w h] pixels (figure coords)

    % Convert to normalized figure units
    oldFigUnits = fig.Units;
    fig.Units = 'pixels';
    figp = fig.Position; % [x y w h] pixels

    y0 = pbpix(2) / max(figp(4),1);
    h0 = pbpix(4) / max(figp(4),1);

    fig.Units = oldFigUnits;

    cbpos = [x0, y0, wfrac, h0];
end

% ---- draw discrete bar ----
img = reshape(bin_rgb, [nbins, 1, 3]);  % nbins x 1 x 3

hcbar = axes('Parent',fig,'Position',cbpos,'Tag','DCLAW_PLOT15_COLORBAR_AX');
set(hcbar,'Clipping','off','Box','on','Layer','top');
image(hcbar, img);
set(hcbar,'YDir','normal','XTick',[]);
set(hcbar,'YTick',1:nbins);

% ---- tick labels ----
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

% ---- ticks styling ----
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
labcfg = getfield_default(cbcfg,'label',struct());
apply_plot15_colorbar_label(hcbar, side, labcfg);

% ---- restore map axes ----
try
    set(fig,'CurrentAxes',ax);
    axes(ax);
catch
end

end

%==========================================================================
function pb = plotboxpos_pixels(ax)
% Returns plot box position in FIGURE pixels: [x y w h]
fig = ancestor(ax,'figure');

oldFigUnits = fig.Units;
oldAxUnits  = ax.Units;
fig.Units = 'pixels';
ax.Units  = 'pixels';

axp = ax.Position;           % axes rectangle in pixels
xl = xlim(ax); yl = ylim(ax);
dx = abs(xl(2)-xl(1)); dy = abs(yl(2)-yl(1));
dx = max(dx, eps); dy = max(dy, eps);

dar = ax.DataAspectRatio;
if isempty(dar) || any(~isfinite(dar)) || dar(1)<=0 || dar(2)<=0
    dar = [1 1 1];
end

sx = dx / dar(1);
sy = dy / dar(2);
desired = sx / sy;           % desired width/height in display units

avail = axp(3) / axp(4);

pb = axp;
if avail > desired
    % axes too wide -> width limited by height
    newW = axp(4) * desired;
    pb(1) = axp(1) + 0.5*(axp(3)-newW);
    pb(3) = newW;
else
    % axes too tall -> height limited by width
    newH = axp(3) / desired;
    pb(2) = axp(2) + 0.5*(axp(4)-newH);
    pb(4) = newH;
end

ax.Units  = oldAxUnits;
fig.Units = oldFigUnits;
end

% =========================================================================
function ax = pick_main_axes(fig, plotcfg)
% Choose axes that best match plotcfg.extent (ignores PlotType15 colorbar axes).
ax = [];

ex = getfield_default(plotcfg,'extent',struct());
have_extent = isstruct(ex) && all(isfield(ex,{'xmin','xmax','ymin','ymax'}));

axs = findall(fig,'Type','axes');
if isempty(axs), return; end

% Filter out colorbar axes
keep = true(size(axs));
for i = 1:numel(axs)
    tg = "";
    try, tg = string(get(axs(i),'Tag')); catch, end
    if tg == "DCLAW_PLOT15_COLORBAR_AX"
        keep(i) = false;
    end
end
axs = axs(keep);
if isempty(axs), return; end

if ~have_extent
    ax = pick_largest_axes(axs);
    return
end

tx = [double(ex.xmin), double(ex.xmax)];
ty = [double(ex.ymin), double(ex.ymax)];
sx = max(abs(tx(2)-tx(1)), eps);
sy = max(abs(ty(2)-ty(1)), eps);

bestScore = inf;
bestAx = [];

for i = 1:numel(axs)
    a = axs(i);
    try
        xl = xlim(a); yl = ylim(a);
        mismatch = (abs(xl(1)-tx(1))+abs(xl(2)-tx(2)))/sx + ...
                   (abs(yl(1)-ty(1))+abs(yl(2)-ty(2)))/sy;
        p = get(a,'Position');
        area = p(3)*p(4);
        score = mismatch - 0.05*area;
        if score < bestScore
            bestScore = score;
            bestAx = a;
        end
    catch
    end
end

ax = bestAx;
if isempty(ax) || ~ishghandle(ax)
    ax = pick_largest_axes(axs);
end
end

function ax = pick_largest_axes(axs)
ax = [];
bestA = -inf;
best = [];
for i = 1:numel(axs)
    try
        p = get(axs(i),'Position');
        a = p(3)*p(4);
        if a > bestA
            bestA = a;
            best = axs(i);
        end
    catch
    end
end
ax = best;
end

% =========================================================================
function apply_plot15_colorbar_label(hcbar, side, labcfg)
%APPLY_PLOT15_COLORBAR_LABEL Draw PlotType=15 colorbar label with inside/outside control.
%
% Inputs:
%   hcbar : handle to the colorbar axes we created
%   side  : 'right' if bar is eastoutside, 'left' if bar is westoutside
%   labcfg: struct from JSON (colorbar.label)
%
% Supported labcfg fields:
%   mode        : "auto" (default) | "manual" | "off"
%   text        : label text (required unless mode="off")
%   font_size   : numeric (default 14)
%   rotation    : numeric (default 90)
%   interpreter : "none" (default) | "latex" | ...
%   gap_px      : numeric (default 16) used for auto spacing
%   side        : "outside" (default) | "inside" (auto mode only)
%   units       : "pixels" (default) | "normalized" (manual mode only)
%   position    : [x y] (manual mode only; in chosen units)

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
    try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end
    return
end

% --- label appearance ---
lfs   = double(getfield_default(labcfg,'font_size',14));
gap_px = double(getfield_default(labcfg,'gap_px',16));
rot   = double(getfield_default(labcfg,'rotation',90));
interp = char(string(getfield_default(labcfg,'interpreter','none')));

% --- auto placement side relative to the bar: inside/outside ---
label_side = lower(string(getfield_default(labcfg,'side','outside')));

try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end

oldUnits = get(hcbar,'Units');
set(hcbar,'Units','pixels');
cbpix = get(hcbar,'Position');   % [x y w h] pixels (within figure)
ti    = get(hcbar,'TightInset'); % [L B R T] pixels

% default alignment (may be overridden below)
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
    is_outer = (label_side == "outside");

    if strcmp(side,'right')
        if is_outer
            % eastoutside bar, label outside (right of ticks)
            xpix = cbpix(3) + ti(3) + gap_px;
            ha = 'left';
        else
            % eastoutside bar, label inside (between map and bar)
            xpix = -gap_px;
            ha = 'right';
        end
    else
        if is_outer
            % westoutside bar, label outside (left of ticks)
            xpix = -ti(1) - gap_px;
            ha = 'right';
        else
            % westoutside bar, label inside (between map and bar)
            xpix = cbpix(3) + gap_px;
            ha = 'left';
        end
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

% Pixel-center vertically (robust to font metrics)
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
    else
        gap_frac = 0.006;
    end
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
