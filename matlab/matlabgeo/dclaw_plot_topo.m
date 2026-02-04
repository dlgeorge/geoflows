% dclaw_plot_topo.m  (SCRIPT)  PlotType=15
%
% PT13-style topo rendering (no hillshade):
%   topo2colors = mapzcolors(topo2, topo_colormap)
% with covered_ind mask.
%
% JSON (recommended):
%   plotcfg.topo.show (bool)
%   plotcfg.topo.mode = "colormap"
%   plotcfg.topo.z_offset (number)
%   plotcfg.topo.colormap.mode = "constant_gray" | "cmap_ref"
%   plotcfg.topo.colormap.gray  (0..1)            [for constant_gray]
%   plotcfg.topo.colormap.range = [zmin zmax]     [for constant_gray OR caxis anchor]
%   plotcfg.topo.colormap.cmap_ref (string func)  [for cmap_ref]
%
% Back-compat:
%   plotcfg.topo.constant_gray (scalar) still honored if present.
%
% Expects in caller scope: topo2, X, Y, level, xedge, yedge

% --- pull plotcfg robustly ---
if ~exist('plotcfg','var') || ~isstruct(plotcfg)
    global DCLAW_PLOT
    if isstruct(DCLAW_PLOT) && isfield(DCLAW_PLOT,'plotcfg')
        plotcfg = DCLAW_PLOT.plotcfg;
    else
        try, plotcfg = evalin('base','plotcfg'); catch, plotcfg = struct(); end
    end
end

tcfg = struct();
if isfield(plotcfg,'topo') && isstruct(plotcfg.topo)
    tcfg = plotcfg.topo;
end
if isfield(tcfg,'show') && ~isempty(tcfg.show) && ~logical(tcfg.show)
    return
end

% topo.mode is informational here; we always do PT13-style colormap rendering
zoff = 0.0;
if isfield(tcfg,'z_offset') && ~isempty(tcfg.z_offset)
    zoff = tcfg.z_offset;
end

% ----------------------------------------------------------------------
% Build topo_colormap as Nx4 [z R G B]
% Default is PT13 constant gray.
% ----------------------------------------------------------------------
% Default gray
g = 0.72;

% Prefer new schema: topo.colormap.gray
if isfield(tcfg,'colormap') && isstruct(tcfg.colormap) && isfield(tcfg.colormap,'gray') && ~isempty(tcfg.colormap.gray)
    g = tcfg.colormap.gray;
end
% Back-compat: topo.constant_gray
if isfield(tcfg,'constant_gray') && ~isempty(tcfg.constant_gray)
    g = tcfg.constant_gray;
end
g = max(0,min(1,g));

% Default range
zmin = 0; zmax = 10000;

% Prefer JSON-provided range
if isfield(tcfg,'colormap') && isstruct(tcfg.colormap) && isfield(tcfg.colormap,'range') ...
        && ~isempty(tcfg.colormap.range) && numel(tcfg.colormap.range)==2
    zmin = tcfg.colormap.range(1);
    zmax = tcfg.colormap.range(2);
end
if ~isfinite(zmin) || ~isfinite(zmax) || zmax==zmin
    zmin = 0; zmax = 10000;
end

topo_colormap = [zmin g g g; zmax g g g];

% Optional: allow cmap_ref override
if isfield(tcfg,'colormap') && isstruct(tcfg.colormap) && ...
   isfield(tcfg.colormap,'cmap_ref') && ~isempty(tcfg.colormap.cmap_ref)

    C = [];
    ref = char(string(tcfg.colormap.cmap_ref));
    try
        C = feval(ref);  % Nx3
    catch ME
        warning('dclaw_plot_topo: failed topo cmap_ref "%s": %s (using constant gray)', ref, ME.message);
        C = [];
    end

    if ~isempty(C) && size(C,2)==3
        % If range present, use it; else use per-patch topo range (PT13 behavior)
        zmin2 = min(topo2(:)); zmax2 = max(topo2(:));
        if isfield(tcfg.colormap,'range') && ~isempty(tcfg.colormap.range) && numel(tcfg.colormap.range)==2
            zmin2 = tcfg.colormap.range(1);
            zmax2 = tcfg.colormap.range(2);
        end
        if ~isfinite(zmin2) || ~isfinite(zmax2) || zmax2==zmin2
            zmin2 = 0; zmax2 = 1;
        end
        topo_colormap = [linspace(zmin2,zmax2,size(C,1)).', C];
    end
end

% --- colors + covered mask (PT13-style) ---
topo2colors = mapzcolors(topo2, topo_colormap);

set_covered_ind
topo2colors(:,:,1) = topo2colors(:,:,1) .* covered_ind;
topo2colors(:,:,2) = topo2colors(:,:,2) .* covered_ind;
topo2colors(:,:,3) = topo2colors(:,:,3) .* covered_ind;

% --- plot topo ---
htopo = surf(X, Y, topo2 .* covered_ind + zoff, topo2colors);

if (PlotGrid(level)==1)
    set(htopo,'FaceColor','interp','EdgeColor',[.5 .5 .5]);
else
    set(htopo,'FaceColor','interp','EdgeColor','none');
end

% PlotType=15: no alpha
try, set(htopo,'FaceAlpha',1.0); catch, end
try, set(htopo,'AlphaData',[]); catch, end
try, set(htopo,'EdgeAlpha',0.2); catch, end

if (PlotGridEdges(level)==1)
    line(xedge,0*xedge+yedge(1),topo2(:,1)+1000,'Color','k','LineWidth',1);
    line(xedge,0*xedge+yedge(end),topo2(:,end)+1000,'Color','k','LineWidth',1);
    line(0*yedge+xedge(1),yedge,topo2(1,:)+1000,'Color','k','LineWidth',1);
    line(0*yedge+xedge(end),yedge,topo2(end,:)+1000,'Color','k','LineWidth',1);
end

hold on
try, assignin('base','htopo',htopo); catch, end
