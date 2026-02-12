plotcfg   = evalin('base','plotcfg');
plotcache = evalin('base','plotcache');

apply_figure_config(plotcfg);
drawnow;
mapview_cfg(plotcfg);
drawnow;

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

% ---- colorbar LAST ----
apply_colorbar(plotcfg, hsurf, ax);

% One more draw so the saved frame is the final layout
drawnow;
makeframefigure_runfolder
