set(gca,'FontSize',16);

plotcfg   = evalin('base','plotcfg');
plotcache = evalin('base','plotcache');

apply_figure_config(plotcfg);
mapview_cfg(plotcfg);

delete(findall(gcf,'Type','light'));
camlight left
lighting gouraud
material dull

apply_lighting_cfg(plotcfg);


hsurf = evalin('base','hsurf');
ax = gca; % gca after mapview_cfg(plotcfg) should be the map axes
apply_colorbar(plotcfg, hsurf, ax);


axes(hsurf.Parent);
plot_gauges_cached(plotcache.gauges);

drawnow;
makeframepng_runfolder
