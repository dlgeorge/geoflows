set(gca,'FontSize',16);

plotcfg   = evalin('base','plotcfg');
plotcache = evalin('base','plotcache');

apply_figure_config(plotcfg);
mapview_cfg(plotcfg);

% Ensure the map axes is the current axes (mapview_cfg uses gca internally)
ax = gca;

delete(findall(gcf,'Type','light'));
camlight left
lighting gouraud
material dull

apply_lighting_cfg(plotcfg);

hsurf = evalin('base','hsurf');

% Colorbar should come AFTER mapview_cfg (and after aspect/limits are set)
apply_colorbar(plotcfg, hsurf, ax);

% Make sure overlays draw on the map axes (not the colorbar axes)
axes(ax);
plot_gauges_cached(plotcache.gauges);

drawnow;
makeframefigure_runfolder

