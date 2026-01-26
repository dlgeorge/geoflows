function apply_figure_config(cfg)
%APPLY_FIGURE_CONFIG Apply figure window properties from cfg.figure.
%
% Handles:
%   - height_px, width_px, position_px
%   - autosize_width (optional): width = height * (map_aspect) + colorbar_allow_px
%
% Safe: no-ops if fields missing. Never throws (warns at most).

try
    fig = gcf;
    set(fig,'Units','pixels','Color','w','PaperPositionMode','auto');

    if ~isstruct(cfg), return; end

    % ---- figure block ----
    if ~isfield(cfg,'figure') || ~isstruct(cfg.figure)
        return
    end
    f = cfg.figure;

    pos = get(fig,'Position');   % [x y w h]

    % height/width first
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

    % ---- optional autosize width ----
    autosize = true;
    if isfield(f,'autosize_width') && ~isempty(f.autosize_width)
        autosize = logical(f.autosize_width);
    end
    if ~autosize
        return
    end

    % Need extent to compute aspect
    if ~isfield(cfg,'extent') || ~isstruct(cfg.extent)
        return
    end
    ex = cfg.extent;
    req = {'xmin','ymin','xmax','ymax'};
    for k = 1:numel(req)
        if ~isfield(ex,req{k}) || isempty(ex.(req{k}))
            return
        end
    end

    W = ex.xmax - ex.xmin;
    H = ex.ymax - ex.ymin;
    if ~isfinite(W) || ~isfinite(H) || H == 0
        return
    end

    Wcb = 170;
    if isfield(f,'colorbar_allow_px') && ~isempty(f.colorbar_allow_px)
        Wcb = f.colorbar_allow_px;
    end

    % Re-read current pos in case the window manager adjusted it
    pos = get(fig,'Position');
    Hfig = pos(4);

    map_aspect = W / H;  % width/height in data units
    pos(3) = round(Hfig * map_aspect + Wcb);
    set(fig,'Position',pos);

catch ME
    warning('apply_figure_config:failed','%s', ME.message);
end
end
