function plot_gauges_cached(G, varargin)
%PLOT_GAUGES_CACHED Plot precomputed gauges cache G (from build_gauges_cache).

if isempty(G) || ~isfield(G,'show') || ~G.show
    return
end

ax = gca;
if ~isempty(varargin)
    for k = 1:2:numel(varargin)
        if strcmpi(varargin{k},'Parent')
            ax = varargin{k+1};
        end
    end
end

z = G.z;

mi = G.style.marker_inner;
mo = G.style.marker_outer;
lb = G.style.label;

hold(ax,'on');

for i = 1:numel(G.x)
    plot3(ax, G.x(i), G.y(i), z, mi.marker, 'MarkerSize', mi.size, 'Color', mi.color);
    plot3(ax, G.x(i), G.y(i), z, mo.marker, 'MarkerSize', mo.size, 'Color', mo.color, 'LineWidth', mo.line_width);

    ht = text(ax, G.x(i)+G.dx(i), G.y(i)+G.dy(i), z, G.label{i}, ...
        'FontSize', lb.font_size, 'Color', lb.color, 'Clipping','off');

    if isfield(lb,'background') && ~strcmpi(lb.background,'none')
        set(ht,'BackgroundColor', lb.background, 'Margin', lb.margin);
    end
end

hold(ax,'off');
end
