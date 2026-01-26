function autosize_figure_width(cfg)
%AUTOSIZE_FIGURE_WIDTH Resize figure width to match map aspect + colorbar allowance.
%
% Uses cfg.figure.autosize_width (default true)
% Uses cfg.colorbar.allow_px if present, else cfg.figure.colorbar_allow_px, else 170.

if ~isstruct(cfg)
    return
end

fig = gcf;
set(fig,'Units','pixels');

% toggle
autosize = true;
if isfield(cfg,'figure') && isfield(cfg.figure,'autosize_width') && ~isempty(cfg.figure.autosize_width)
    autosize = logical(cfg.figure.autosize_width);
end
if ~autosize
    return
end

% require extent for aspect
if ~isfield(cfg,'extent') || ~all(isfield(cfg.extent, {'xmin','ymin','xmax','ymax'}))
    return
end
x1 = cfg.extent.xmin; x2 = cfg.extent.xmax;
y1 = cfg.extent.ymin; y2 = cfg.extent.ymax;

W = (x2 - x1);
H = (y2 - y1);
if H == 0
    return
end
map_aspect = W / H;   % width/height in data units

% allow pixels for colorbar / padding
Wcb = 170;
if isfield(cfg,'colorbar') && isstruct(cfg.colorbar) && isfield(cfg.colorbar,'allow_px') && ~isempty(cfg.colorbar.allow_px)
    Wcb = cfg.colorbar.allow_px;
elseif isfield(cfg,'figure') && isfield(cfg.figure,'colorbar_allow_px') && ~isempty(cfg.figure.colorbar_allow_px)
    Wcb = cfg.figure.colorbar_allow_px;
end

pos = get(fig,'Position');   % [x y w h]
Hfig = pos(4);
pos(3) = round(Hfig * map_aspect + Wcb);
set(fig,'Position',pos);
end
