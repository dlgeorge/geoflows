function hcbar = apply_colorbar(plotcfg, hsurf, ax_ref)
%APPLY_COLORBAR  PlotType=15 custom discrete colorbar for TRUECOLOR surfaces.
%
% Supports:
%   colorbar.location: eastoutside | westoutside | northoutside | southoutside
%   colorbar.ticks.side: "outside" (for now)
%   colorbar.label.side: "inside" | "outside"
%
% Auto layout uses rendered DATA plotbox (pixels) so bar matches map ink.
% Uses a single placement gap concept:
%   placement.gap_to_axes_px or placement.gap_to_axes_frac
% applied along the direction from map->colorbar (x for E/W, y for N/S).
%
% NOTE ON "SETTLING":
% MATLAB often needs an initial render pass before DataAspectRatio/tick extents
% stabilize. This routine does a "settle pass" in AUTO mode: it computes an
% initial position, draws the bar, forces a draw, then recomputes the plotbox
% and updates the bar position once. This eliminates frame-to-frame jumping
% during the first few frames.

hcbar = [];
if nargin < 1 || ~isstruct(plotcfg), return; end %#ok<NASGU>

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

% ---- thickness of bar (short dimension) ----
wfrac = double(getfield_default(cbcfg,'width_frac',0.02)); % thickness (short dimension)
wfrac = max(0.006, min(0.25, wfrac));

% ---- location ----
loc = lower(string(getfield_default(cbcfg,'location','eastoutside')));
is_east  = (loc == "eastoutside");
is_west  = (loc == "westoutside");
is_north = (loc == "northoutside");
is_south = (loc == "southoutside");

if ~(is_east || is_west || is_north || is_south)
    error('apply_colorbar: unsupported location "%s".', loc);
end

if is_east || is_west
    orient = "vertical";
else
    orient = "horizontal";
end

% ---- placement config ----
pl = getfield_default(cbcfg,'placement',struct());
pl_mode = lower(string(getfield_default(pl,'mode','auto')));

% single conceptual gap between map and bar, expressed in both x/y normalized
[gap_x, gap_y] = compute_gap_to_axes(pl, fig_w, fig_h);

% ---- label reserve (AUTO only; computed once, does not depend on plotbox) ----
labcfg = getfield_default(cbcfg,'label',struct());
reserve_x = 0;
reserve_y = 0;
if isstruct(labcfg) && lower(string(getfield_default(labcfg,'mode','auto'))) ~= "off"
    if lower(string(getfield_default(labcfg,'side','outside'))) == "inside"
        reserve_px = double(getfield_default(labcfg,'reserve_px',[]));
        if isempty(reserve_px)
            lfs = double(getfield_default(labcfg,'font_size',14));
            gap = double(getfield_default(labcfg,'gap_px',16));
            reserve_px = gap + 0.75*lfs + 8; % heuristic
        end
        reserve_x = reserve_px / max(fig_w,1);
        reserve_y = reserve_px / max(fig_h,1);
    end
end

% ---- compute cb position ----
cbpos = [];
did_auto = false;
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
    did_auto = true;

    % AUTO placement:
    %  - bar spans rendered DATA plotbox along the long dimension
    %  - thickness given by width_frac
    %  - reserve extra space if label.side == "inside"

    % Initial settle pass: ensure xlim/ylim/aspect/ticks are rendered
    drawnow;

    cbpos = cbpos_from_plotbox(ax, orient, loc, wfrac, gap_x, gap_y, reserve_x, reserve_y, fig_w, fig_h);
end

% ---- draw discrete bar ----
hcbar = axes('Parent',fig,'Position',cbpos,'Tag','DCLAW_PLOT15_COLORBAR_AX');
set(hcbar,'Clipping','off','Box','on','Layer','top');

if orient == "vertical"
    % nbins x 1 image
    img = reshape(bin_rgb, [nbins, 1, 3]);
    image(hcbar, img);
    set(hcbar,'YDir','normal','XTick',[]);
    set(hcbar,'YTick',1:nbins);
else
    % 1 x nbins image
    imgv = reshape(bin_rgb, [nbins, 1, 3]);     % nbins x 1 x 3
    imgh = permute(imgv, [2 1 3]);              % 1 x nbins x 3
    image(hcbar, imgh);
    set(hcbar,'YDir','normal','YTick',[]);
    set(hcbar,'XTick',1:nbins);
end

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

if orient == "vertical"
    set(hcbar,'YTickLabel',labels);
else
    set(hcbar,'XTickLabel',labels);
end

% ---- ticks styling ----
tickcfg = getfield_default(cbcfg,'ticks',struct());
tick_side = lower(string(getfield_default(tickcfg,'side','outside')));
if tick_side ~= "outside"
    error('apply_colorbar: ticks.side currently supports only "outside".');
end

if orient == "vertical"
    if is_east
        set(hcbar,'YAxisLocation','right');
    else
        set(hcbar,'YAxisLocation','left');
    end
else
    if is_north
        set(hcbar,'XAxisLocation','top');
    else
        set(hcbar,'XAxisLocation','bottom');
    end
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
        if orient == "vertical"
            line(hcbar, [0.5 1.5], [i+0.5 i+0.5], 'Color','k','LineWidth',lw);
        else
            line(hcbar, [i+0.5 i+0.5], [0.5 1.5], 'Color','k','LineWidth',lw);
        end
    end
    hold(hcbar,'off');
end

% ---- label ----
apply_plot15_colorbar_label(hcbar, loc, orient, labcfg);

% ---- FINAL settle pass (AUTO only): recompute plotbox after ticks/label exist ----
if did_auto
    try
        drawnow;  % finalize text extents / tight insets / aspect layout
        cbpos2 = cbpos_from_plotbox(ax, orient, loc, wfrac, gap_x, gap_y, reserve_x, reserve_y, fig_w, fig_h);
        set(hcbar,'Position',cbpos2);
    catch
    end
end

% ---- restore map axes ----
try
    set(fig,'CurrentAxes',ax);
    axes(ax);
catch
end

end

%==========================================================================
function cbpos = cbpos_from_plotbox(ax, orient, loc, wfrac, gap_x, gap_y, reserve_x, reserve_y, fig_w, fig_h)
% Compute colorbar position (normalized figure units) from rendered plotbox.

pbpix = plotboxpos_pixels(ax);  % [x y w h] in figure pixels
pb = [pbpix(1)/max(fig_w,1), pbpix(2)/max(fig_h,1), pbpix(3)/max(fig_w,1), pbpix(4)/max(fig_h,1)];

is_east  = (loc == "eastoutside");
is_west  = (loc == "westoutside");
is_north = (loc == "northoutside");
is_south = (loc == "southoutside");

if orient == "vertical"
    y0 = pb(2);
    h0 = pb(4);
    w0 = wfrac;

    if is_east
        x0 = pb(1) + pb(3) + gap_x + reserve_x;
    elseif is_west
        x0 = pb(1) - gap_x - w0 - reserve_x;
    else
        error('cbpos_from_plotbox: vertical orient requires eastoutside or westoutside.');
    end

    cbpos = [x0, y0, w0, h0];

else
    x0 = pb(1);
    w0 = pb(3);
    h0 = wfrac;

    if is_north
        y0 = pb(2) + pb(4) + gap_y + reserve_y;
    elseif is_south
        y0 = pb(2) - gap_y - h0 - reserve_y;
    else
        error('cbpos_from_plotbox: horizontal orient requires northoutside or southoutside.');
    end

    cbpos = [x0, y0, w0, h0];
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
desired = sx / sy;           % desired width/height

avail = axp(3) / axp(4);

pb = axp;
if avail > desired
    newW = axp(4) * desired;
    pb(1) = axp(1) + 0.5*(axp(3)-newW);
    pb(3) = newW;
else
    newH = axp(3) / desired;
    pb(2) = axp(2) + 0.5*(axp(4)-newH);
    pb(4) = newH;
end

ax.Units  = oldAxUnits;
fig.Units = oldFigUnits;
end

% =========================================================================
function ax = pick_main_axes(fig, plotcfg)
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
function [gap_x, gap_y] = compute_gap_to_axes(pl, fig_w, fig_h)
% Single conceptual gap between map and colorbar.
% If gap_to_axes_px is provided, apply it in pixels and convert to x/y normalized.
% Else if gap_to_axes_frac is provided, use it directly for both x/y.
% Else default 0.006.

if ~isstruct(pl), pl = struct(); end

gpx = getfield_default(pl,'gap_to_axes_px',[]);
if ~isempty(gpx)
    gpx = double(gpx);
    gap_x = gpx / max(fig_w,1);
    gap_y = gpx / max(fig_h,1);
else
    gf = getfield_default(pl,'gap_to_axes_frac',[]);
    if ~isempty(gf)
        gf = double(gf);
    else
        gf = 0.006;
    end
    gap_x = gf;
    gap_y = gf;
end

gap_x = max(0, gap_x);
gap_y = max(0, gap_y);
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

%===============================================================================
function apply_plot15_colorbar_label(hcbar, loc, orient, labcfg)
%APPLY_PLOT15_COLORBAR_LABEL Label for PlotType=15 colorbar.
%
% labcfg fields:
%   mode: "auto" | "manual" | "off"
%   text, font_size, rotation (optional), interpreter, gap_px
%   side: "outside" | "inside"   (auto mode)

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

lfs    = double(getfield_default(labcfg,'font_size',14));
gap_px = double(getfield_default(labcfg,'gap_px',16));
interp = char(string(getfield_default(labcfg,'interpreter','none')));
label_side = lower(string(getfield_default(labcfg,'side','outside')));

% ---- rotation: allow override, but default by orientation ----
rot = [];
if isfield(labcfg,'rotation')
    rot = labcfg.rotation;
end

% Treat NaN / [] / empty string as "not specified"
if isempty(rot) || (isnumeric(rot) && ~isfinite(rot))
    if orient == "vertical"
        rot = 90;
    else
        rot = 0;
    end
else
    rot = double(rot);
    if orient == "horizontal" && abs(rot-90) < 1e-9
        rot = 0;
    end
end

try, delete(findall(hcbar,'Tag','DCLAW_PLOT15_CBAR_LABEL')); catch, end

oldUnits = get(hcbar,'Units');
set(hcbar,'Units','pixels');
cbpix = get(hcbar,'Position');   % [x y w h] pixels
ti    = get(hcbar,'TightInset'); % [L B R T] pixels

% -------------------------------------------------------------------------
% Compute label anchor point in hcbar pixel coordinates
% -------------------------------------------------------------------------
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
    ha = 'center';
    va = 'middle';

else
    is_outer = (label_side == "outside");
    xpix = 0; ypix = 0; ha = 'center'; va = 'middle';

    if orient == "vertical"
        % East/west: label placed left/right of bar
        is_east = (loc == "eastoutside");

        if is_east
            if is_outer
                xpix = cbpix(3) + ti(3) + gap_px;  ha = 'left';
            else
                xpix = -gap_px;                   ha = 'right';
            end
        else % west
            if is_outer
                xpix = -ti(1) - gap_px;           ha = 'right';
            else
                xpix = cbpix(3) + gap_px;         ha = 'left';
            end
        end

        ypix = 0.5 * cbpix(4);
        va = 'middle';

    else
        % North/south: label placed above/below bar
        is_north = (loc == "northoutside");

        if is_north
            if is_outer
                ypix = cbpix(4) + ti(4) + gap_px;  va = 'bottom';
            else
                ypix = -gap_px;                    va = 'top';
            end
        else % south
            if is_outer
                ypix = -ti(2) - gap_px;            va = 'top';
            else
                ypix = cbpix(4) + gap_px;          va = 'bottom';
            end
        end

        xpix = 0.5 * cbpix(3);
        ha = 'center';
    end
end

% -------------------------------------------------------------------------
% Create text
% -------------------------------------------------------------------------
ht = text('Parent',hcbar, ...
    'Units','pixels', ...
    'Position',[xpix, ypix, 0], ...
    'String',txt, ...
    'Rotation',rot, ...
    'HorizontalAlignment',ha, ...
    'VerticalAlignment',va, ...
    'FontSize',lfs, ...
    'Interpreter',interp, ...
    'Clipping','off', ...
    'Tag','DCLAW_PLOT15_CBAR_LABEL');

% -------------------------------------------------------------------------
% Pixel-center correction using Extent
% -------------------------------------------------------------------------
drawnow;
try
    ex = get(ht,'Extent'); % [x y w h] pixels
    if orient == "vertical"
        target = ypix;
        center = ex(2) + 0.5*ex(4);
        d = target - center;
        p = get(ht,'Position');
        p(2) = p(2) + d;
        set(ht,'Position',p);
    else
        target = xpix;
        center = ex(1) + 0.5*ex(3);
        d = target - center;
        p = get(ht,'Position');
        p(1) = p(1) + d;
        set(ht,'Position',p);
    end
catch
end

set(hcbar,'Units',oldUnits);
end

% =========================================================================
function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
