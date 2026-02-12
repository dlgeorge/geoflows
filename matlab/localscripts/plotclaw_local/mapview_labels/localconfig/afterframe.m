plotcfg   = evalin('base','plotcfg');
plotcache = evalin('base','plotcache');

apply_figure_config(plotcfg);
mapview_cfg(plotcfg);

ax = gca;
try, set(ax,'ActivePositionProperty','position'); catch, end

delete(findall(gcf,'Type','light'));
camlight left
lighting gouraud
material dull
apply_lighting_cfg(plotcfg);

hsurf = evalin('base','hsurf');

% ---- overlays first (these can affect tightinset / extents) ----
axes(ax);
plot_gauges_cached(plotcache.gauges);

% Force renderer/layout to settle with overlays present
drawnow;
drawnow;
pb1 = plotboxpos_pixels(ax);
drawnow;
pb2 = plotboxpos_pixels(ax);
fprintf('pb1=[%.1f %.1f %.1f %.1f] pb2=[%.1f %.1f %.1f %.1f]\n', pb1, pb2);

% ---- colorbar LAST ----
apply_colorbar(plotcfg, hsurf, ax);

% One more draw so the saved frame is the final layout
drawnow;
makeframefigure_runfolder
