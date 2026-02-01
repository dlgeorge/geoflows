% dclaw_plot_surface.m  (SCRIPT)
%
% Plot the flow surface (eta2) colored by eta2color using PlotType=15 config.
% - DOES NOT use flow_colormap.
% - Uses plotcfg.colorbar + fieldmeta.breaks (if present) to choose colors.

% --- pull plotcfg / fieldmeta if available ---
plotcfg = struct();
fieldmeta = struct();
try, plotcfg   = evalin('base','plotcfg');   catch, end
try, fieldmeta = evalin('base','fieldmeta'); catch, end

% --- choose colormap + discretization ---
[C, is_discrete] = dclaw_resolve_colormap(plotcfg, fieldmeta);

% map scalar -> rgb
if is_discrete
    eta2colors = mapzcolors(eta2color, C, 1);   % discrete_colormap=1
else
    % continuous colormap: mapzcolors will treat C(:,2:4) as ramp if C is Nx4,
    % or you can just set colormap and let MATLAB scale.
    if size(C,2) == 3
        colormap(C);
        % Build a truecolor array anyway for surf:
        eta2colors = ind2rgb( ...
            max(1, min(size(C,1), round(rescale(eta2color,1,size(C,1))))), C);
    else
        eta2colors = mapzcolors(eta2color, C, 0);
    end
end

% ---- masking (same as dig_plot_surface) ----
set_covered_ind
eta2colors(:,:,1) = eta2colors(:,:,1) .* covered_ind;

geo_set_dry_ind
eta2colors(:,:,1) = eta2colors(:,:,1) .* dry_ind;

% ---- plot surface ----
hsurf = surf(X, Y, eta2.*dry_ind.*covered_ind, eta2colors);

if (PlotGrid(level)==1)
    set(hsurf,'FaceColor','interp','EdgeColor',[.5 .5 .5]);
else
    set(hsurf,'FaceColor','interp','EdgeColor','none');
end

hsurf.AlphaData = alpha_ind;
hsurf.AlphaDataMapping ='none';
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
