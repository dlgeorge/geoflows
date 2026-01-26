function autosize_figure_width(cfg)
%AUTOSIZE_FIGURE_WIDTH Resize figure width to match map aspect + colorbar allowance.
%
% Uses:
%   cfg.figure.autosize_width (default true)
%   cfg.colorbar.allow_px (preferred) else cfg.figure.colorbar_allow_px else 170
% Optional:
%   cfg.figure.min_width_px, cfg.figure.max_width_px

if ~isstruct(cfg), return; end

% toggle
autosize = true;
if isfield(cfg,'figure') && isfield(cfg.figure,'autosize_width') && ~isempty(cfg.figure.autosize_width)
    autosize = logical(cfg.figure.autosize_width);
end
if ~autosize, return; end

% require extent for aspect
if ~isfield(cfg,'extent') || ~all(isfield(cfg.extent, {'xmin','ymin','xmax','ymax'}))
    return
end

x1 = cfg.extent.xmin; x2 = cfg.extent.xmax;
y1 = cfg.extent.ymin; y2 = cfg.extent.ymax;

W = (x2 - x1);
H = (y2 - y1);

if ~isfinite(W) || ~isfinite(H) || H == 0
    return
end

map_aspect = W / H;   % data width/height

% allow pixels for colorbar / padding
Wcb = 170;
if isfield(cfg,'colorbar') && isstruct(cfg.colorbar) && isfield(cfg.colorbar,'allow_px') && ~isempty(cfg.colorbar.allow_px)
    Wcb = cfg.colorbar.allow_px;
elseif isfield(cfg,'figure') && isfield(cfg.figure,'colorbar_allow_px') && ~isempty(cfg.figure.colorbar_allow_px)
    Wcb = cfg.figure.colorbar_allow_px;
end
if ~isfinite(Wcb), Wcb = 170; end

fig = gcf;
set(fig,'Units','pixels');
pos = get(fig,'Position');   % [x y w h]
Hfig = pos(4);

newW = round(Hfig * map_aspect + Wcb);

% optional clamps
minW = [];
maxW = [];
if isfield(cfg,'figure') && isstruct(cfg.figure)
    if isfield(cfg.figure,'min_width_px'), minW = cfg.figure.min_width_px; end
    if isfield(cfg.figure,'max_width_px'), maxW = cfg.figure.max_width_px; end
end
if ~isempty(minW) && isfinite(minW), newW = max(newW, round(minW)); end
if ~isempty(maxW) && isfinite(maxW), newW = min(newW, round(maxW)); end

% keep left edge fixed; only change width
pos(3) = newW;
set(fig,'Position',pos);
end
