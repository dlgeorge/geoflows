function apply_figure_config(cfg)
%APPLY_FIGURE_CONFIG Apply basic figure window properties from cfg.figure.
% Safe: no-ops if fields missing.

fig = gcf;
set(fig,'Units','pixels','Color','w','PaperPositionMode','auto');

if ~isstruct(cfg) || ~isfield(cfg,'figure') || ~isstruct(cfg.figure)
    return
end

f = cfg.figure;
pos = get(fig,'Position');   % [x y w h]

% height/width
if isfield(f,'height_px') && ~isempty(f.height_px)
    pos(4) = f.height_px;
end
if isfield(f,'width_px') && ~isempty(f.width_px)
    pos(3) = f.width_px;
end

% screen position (x,y)
if isfield(f,'position_px') && ~isempty(f.position_px) && numel(f.position_px) >= 2
    pos(1) = f.position_px(1);
    pos(2) = f.position_px(2);
end

set(fig,'Position',pos);
end
