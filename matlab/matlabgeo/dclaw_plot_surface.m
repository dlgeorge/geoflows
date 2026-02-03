% dclaw_plot_surface.m  (SCRIPT)
%
% Plot the flow surface (eta2) colored by eta2color using PlotType=15 config.
%
% Schema (PlotType=15, clean):
%   plotcfg.field.colormap : controls mapping (bins, cmap_ref, breaks, tick fmt, etc.)
%   plotcfg.field.colorbar : controls whether/how a colorbar is drawn (label, fontsize, location, etc.)
%
% Note: colormapping MUST happen even if plotcfg.field.colorbar.show=false.

% --- pull plotcfg / fieldmeta ---
plotcfg   = struct();
fieldmeta = struct();
try, plotcfg   = evalin('base','plotcfg');   catch, end
try, fieldmeta = evalin('base','fieldmeta'); catch, end

% --- resolve zcolormap table ---
% C is either Nx4 [z R G B] (preferred) or Nx3 [R G B] (supported with auto z-range)
[C, is_discrete, cmmeta] = dclaw_resolve_colormap(plotcfg, fieldmeta);

% --- ensure we have an Nx4 zcolormap for mapzcolors ---
if isempty(C)
    error('dclaw_plot_surface: no colormap resolved (plotcfg.field.colormap).');
end

if size(C,2) == 3
    % Continuous RGB ramp provided without z-values.
    % Build z-values from cfg range if provided, otherwise from eta2color min/max.
    zmin = [];
    zmax = [];

    % Prefer config-supplied range
    cmcfg = plotcfg.field.colormap;
    if isfield(cmcfg,'range') && ~isempty(cmcfg.range) && numel(cmcfg.range) == 2
        zmin = cmcfg.range(1);
        zmax = cmcfg.range(2);
    else
        % fallback: infer from data (non-NaN)
        zvals = eta2color(~isnan(eta2color));
        if isempty(zvals)
            zmin = 0; zmax = 1;
        else
            zmin = min(zvals(:));
            zmax = max(zvals(:));
            if zmin == zmax
                zmin = zmin - 0.5;
                zmax = zmax + 0.5;
            end
        end
    end

    z = linspace(zmin, zmax, size(C,1)).';
    C = [z, C];   % Nx4
end

% --- map scalar -> RGB truecolor ---
if is_discrete
    eta2colors = mapzcolors(eta2color, C, 1);   % discrete bins (next)
else
    eta2colors = mapzcolors(eta2color, C, 0);   % continuous interpolation
end

% ---- masking (AMR + dry) ----
set_covered_ind
[dry_ind, alpha_ind] = dclaw_set_dry_ind(h2, dry_cutoff, alpha_cutoff);

mask = covered_ind .* dry_ind;  % NaNs propagate into Z

% Apply mask to Z (so topo shows through where dry)
Zplot = eta2 .* mask;

% Apply mask to RGB (robust across MATLAB versions; no implicit expansion needed)
eta2colors(:,:,1) = eta2colors(:,:,1) .* mask;
eta2colors(:,:,2) = eta2colors(:,:,2) .* mask;
eta2colors(:,:,3) = eta2colors(:,:,3) .* mask;

% ---- plot ----
hsurf = surf(X, Y, Zplot, eta2colors);

hsurf.AlphaData = alpha_ind;
hsurf.AlphaDataMapping = 'none';
hsurf.FaceAlpha = 'interp';
hsurf.EdgeAlpha = 0.0;

if (PlotGridEdges(level)==1)
    l1=line(xedge,0*xedge+yedge(1),eta2(:,1)+1000,'Color','k','LineWidth',1);
    l2=line(xedge,0*xedge+yedge(end),eta2(:,end)+1000,'Color','k','LineWidth',1);
    l3=line(0*yedge+xedge(1),yedge,eta2(1,:)+1000,'Color','k','LineWidth',1);
    l4=line(0*yedge+xedge(end),yedge,eta2(end,:)+1000,'Color','k','LineWidth',1);
end

% expose handle for afterframe colorbar parent
try, assignin('base','hsurf',hsurf); catch, end
