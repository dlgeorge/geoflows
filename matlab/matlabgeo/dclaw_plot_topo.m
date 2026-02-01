% dclaw_plot_topo.m  (SCRIPT)
%
% Plot topo surface for PlotType=15.
% Uses plotcfg.topo.mode = "hillshade" or "colormap".
% Expects variables in caller (plotframe2 scope):
%   topo2, X, Y, level, xedge, yedge
%
% Writes htopo and assigns it to base.

% --- pull plotcfg ---
plotcfg = struct();
try, plotcfg = evalin('base','plotcfg'); catch, end

tcfg = struct();
if isstruct(plotcfg) && isfield(plotcfg,'topo') && isstruct(plotcfg.topo)
    tcfg = plotcfg.topo;
end

if isfield(tcfg,'show') && ~isempty(tcfg.show) && ~logical(tcfg.show)
    return
end

mode = "hillshade";
if isfield(tcfg,'mode') && ~isempty(tcfg.mode)
    mode = lower(string(tcfg.mode));
end

zoff = 0.0;
if isfield(tcfg,'z_offset') && ~isempty(tcfg.z_offset)
    zoff = tcfg.z_offset;
end

alpha0 = 1.0;
if isfield(tcfg,'alpha') && ~isempty(tcfg.alpha)
    alpha0 = tcfg.alpha;
end

% --- build base colors for topo ---
switch mode
    case "colormap"
        % resolve topo colormap from cfg (preferred: cmap_ref)
        C = dclaw_resolve_named_cmap(tcfg, "colormap");
        topo2colors = mapzcolors(topo2, [linspace(min(topo2(:)), max(topo2(:)), size(C,1))', C]);

    otherwise  % "hillshade"
        % base color: grayscale of elevation (or use a cmap_ref if you want)
        % scale topo to 0..1:
        Z = topo2;
        zmin = min(Z(:)); zmax = max(Z(:));
        if ~isfinite(zmin) || ~isfinite(zmax) || zmax==zmin
            base = repmat(0.5, [size(Z), 3]);
        else
            s = (Z - zmin) / (zmax - zmin);
            base = cat(3, s, s, s);
        end

        % hillshade intensity
        hscfg = struct();
        if isfield(tcfg,'hillshade') && isstruct(tcfg.hillshade)
            hscfg = tcfg.hillshade;
        end
        az  = getfield_default(hscfg,'az_deg',315);
        alt = getfield_default(hscfg,'alt_deg',45);
        k   = getfield_default(hscfg,'strength',0.75);

        I = hillshade_intensity(Z, az, alt);  % 0..1

        % apply shading: mix base with shaded base
        % (k=0 -> base, k=1 -> fully shaded)
        shade = repmat(I, [1 1 3]);
        topo2colors = (1-k)*base + k*(base.*shade);
end

% --- mask covered cells (same as legacy) ---
set_covered_ind
topo2colors(:,:,1) = topo2colors(:,:,1) .* covered_ind;

% --- plot topo ---
htopo = surf(X, Y, topo2 + zoff, topo2colors);

if (PlotGrid(level)==1)
    set(htopo,'FaceColor','interp','EdgeColor',[.5 .5 .5]);
else
    set(htopo,'FaceColor','interp','EdgeColor','none');
end

htopo.AlphaData = alpha0 * ones(size(topo2));
htopo.AlphaDataMapping ='none';
htopo.FaceAlpha = 'interp';
htopo.EdgeAlpha = .2;

if (PlotGridEdges(level)==1)
    l1=line(xedge,0*xedge+yedge(1),topo2(:,1)+1000,'Color','k','LineWidth',1);
    l2=line(xedge,0*xedge+yedge(end),topo2(:,end)+1000,'Color','k','LineWidth',1);
    l3=line(0*yedge+xedge(1),yedge,topo2(1,:)+1000,'Color','k','LineWidth',1);
    l4=line(0*yedge+xedge(end),yedge,topo2(end,:)+1000,'Color','k','LineWidth',1);
end

hold on

try, assignin('base','htopo',htopo); catch, end


% ---------------- local helpers ----------------

function I = hillshade_intensity(Z, az_deg, alt_deg)
% Simple hillshade on a gridded surface using finite differences.
% Returns intensity in [0,1].
az  = deg2rad(az_deg);
alt = deg2rad(alt_deg);

% gradients (note: spacing ignored; if you want dx/dy correct, pass them in)
[dZdx, dZdy] = gradient(Z);

% slope/aspect style formulation:
slope  = atan( sqrt(dZdx.^2 + dZdy.^2) );
aspect = atan2(dZdy, -dZdx);

I = sin(alt).*sin(slope) + cos(alt).*cos(slope).*cos(az - aspect);
I = max(0, I);             % clamp
I = I / max(I(:) + eps);   % normalize to 0..1
end

function C = dclaw_resolve_named_cmap(tcfg, subfield)
% Resolve tcfg.(subfield).cmap_ref -> Nx3.
C = parula(256);
if ~isstruct(tcfg) || ~isfield(tcfg,subfield) || ~isstruct(tcfg.(subfield))
    return
end
s = tcfg.(subfield);
if isfield(s,'cmap_ref') && ~isempty(s.cmap_ref)
    ref = char(string(s.cmap_ref));
    try
        f = str2func(ref);
        C = f();
    catch
    end
end
end
