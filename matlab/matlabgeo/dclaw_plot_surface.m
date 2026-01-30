% dclaw_plot_surface.m
%
% Like dig_plot_surface, but used by PlotType==15.
% Assumes variables exist in caller workspace:
%   X,Y,eta2,eta2color,flow_colormap,discrete_colormap (optional),
%   level, PlotGrid, PlotGridEdges, xedge,yedge,
%   hu2,h2,hv2,quiverplot,
%   alpha_ind, covered_ind, dry_ind

while ~exist('flow_colormap','var')
  disp('*** You must define flow_colormap (e.g. via setprob or cfg->colormap builder)')
  break
end

if exist('discrete_colormap','var')
    eta2colors = mapzcolors(eta2color,flow_colormap,discrete_colormap);
else
    eta2colors = mapzcolors(eta2color,flow_colormap);
end

% set color to NaN in cells covered by finer grids:
set_covered_ind
eta2colors(:,:,1) = eta2colors(:,:,1) .* covered_ind;

% set color to NaN in dry cells:
geo_set_dry_ind
eta2colors(:,:,1) = eta2colors(:,:,1) .* dry_ind;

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

% Expose surface handle for afterframe (scripts often do evalin('base','hsurf'))
try
    assignin('base','hsurf',hsurf);
catch
end

if (PlotGridEdges(level)==1)
    line(xedge,0*xedge+yedge(1),eta2(:,1)+1000,'Color','k','LineWidth',1);
    line(xedge,0*xedge+yedge(end),eta2(:,end)+1000,'Color','k','LineWidth',1);
    line(0*yedge+xedge(1),yedge,eta2(1,:)+1000,'Color','k','LineWidth',1);
    line(0*yedge+xedge(end),yedge,eta2(end,:)+1000,'Color','k','LineWidth',1);
end

if (level>1 && quiverplot)
    sq=10;
    xq = X(1:sq:end,1:sq:end);
    yq = Y(1:sq:end,1:sq:end);
    zq = eta2(1:sq:end,1:sq:end) + 10.;
    uq = hu2(1:sq:end,1:sq:end)./h2(1:sq:end,1:sq:end);
    vq = hv2(1:sq:end,1:sq:end)./h2(1:sq:end,1:sq:end);
    wq = 0.0*vq;
    quiver3(xq,yq,zq,uq,vq,wq,0,'r')
end
