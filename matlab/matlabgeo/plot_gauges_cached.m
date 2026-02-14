function plot_gauges_cached(G, varargin)
%PLOT_GAUGES_CACHED Plot precomputed gauges cache G (from build_gauges_cache).
%
% Usage:
%   plot_gauges_cached(G)
%   plot_gauges_cached(G,'Parent',ax)

if isempty(G) || ~isfield(G,'show') || ~G.show
    return
end

ax = gca;
for k = 1:2:numel(varargin)
    if strcmpi(varargin{k},'Parent')
        ax = varargin{k+1};
    end
end

z  = G.z;

mi = G.style.marker_inner;   % expects marker/size/color
mo = G.style.marker_outer;   % expects marker/size/color/line_width
lb = G.style.label;          % expects font_size/color/background/margin

% optional defaults if any fields are missing
if ~isfield(mi,'marker'), mi.marker='.'; end
if ~isfield(mi,'size'),   mi.size=18; end
if ~isfield(mi,'color'),  mi.color='w'; end

if ~isfield(mo,'marker'),     mo.marker='o'; end
if ~isfield(mo,'size'),       mo.size=8; end
if ~isfield(mo,'color'),      mo.color='k'; end
if ~isfield(mo,'line_width'), mo.line_width=1; end

if ~isfield(lb,'font_size'),  lb.font_size=15; end
if ~isfield(lb,'color'),      lb.color='k'; end
if ~isfield(lb,'background'), lb.background='none'; end
if ~isfield(lb,'margin'),     lb.margin=2; end

hold(ax,'on');

n = numel(G.x);
for i = 1:n

    if isfield(G,'show_item')
        if ~G.show_item(i)
            continue
        end
    end

    plot3(ax, G.x(i), G.y(i), z, mi.marker, ...
        'MarkerSize', mi.size, 'Color', mi.color);

    plot3(ax, G.x(i), G.y(i), z, mo.marker, ...
        'MarkerSize', mo.size, 'Color', mo.color, 'LineWidth', mo.line_width);

    lbl = G.label{i};
    if isstring(lbl), lbl = char(lbl); end
    if ischar(lbl),   lbl = strtrim(lbl); end

    if ~isempty(lbl)
        ht = text(ax, G.x(i)+G.dx(i), G.y(i)+G.dy(i), z, lbl, ...
            'FontSize', lb.font_size, 'Color', lb.color, 'Clipping','off');

        if ~strcmpi(lb.background,'none')
            set(ht,'BackgroundColor', lb.background, 'Margin', lb.margin);
        end
    end
end

hold(ax,'off');
end
