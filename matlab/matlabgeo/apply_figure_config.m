function apply_figure_config(cfg)
%APPLY_FIGURE_CONFIG  Apply PlotType=15 figure + axes layout from cfg.figure.
%
% What this does (PT13-like behavior):
%   1) Sets figure pixel size/position from cfg.figure.{height_px,width_px,position_px}
%   2) Optional autosize_width: width = height * (extent_aspect) + colorbar_allow_px
%   3) Reserves space for an east/west colorbar by shrinking the MAIN axes width
%      by colorbar_allow_px pixels (converted to normalized units).
%
% JSON keys used:
%   cfg.figure.height_px
%   cfg.figure.width_px
%   cfg.figure.position_px            [x,y]
%   cfg.figure.autosize_width         (bool)
%   cfg.figure.colorbar_allow_px      (pixels, default 170)
%
% Notes:
% - Safe: never throws (warns at most).
% - Call this BEFORE apply_colorbar() each frame (your afterframe does this).
% - The axes shrink is idempotent per frame (we recompute from a stored "base" axes pos).

try
    fig = gcf;
    set(fig,'Units','pixels','Color','w','PaperPositionMode','auto');

    if ~isstruct(cfg) || ~isfield(cfg,'figure') || ~isstruct(cfg.figure)
        return
    end
    f = cfg.figure;

    % ---------------- figure sizing ----------------
    pos = get(fig,'Position');   % [x y w h] in pixels

    if isfield(f,'height_px') && ~isempty(f.height_px)
        pos(4) = double(f.height_px);
    end
    if isfield(f,'width_px') && ~isempty(f.width_px)
        pos(3) = double(f.width_px);
    end
    if isfield(f,'position_px') && ~isempty(f.position_px) && numel(f.position_px) >= 2
        pos(1) = double(f.position_px(1));
        pos(2) = double(f.position_px(2));
    end
    set(fig,'Position',pos);
    % If figure width changed, reset cached base axes position
    try
        prev_w = getappdata(fig,'DCLAW_PREV_FIG_WPX');
        cur_w  = get(fig,'Position'); cur_w = cur_w(3);
        if isempty(prev_w) || ~isequal(prev_w, cur_w)
            setappdata(fig,'DCLAW_BASE_AXPOS',[]);
            setappdata(fig,'DCLAW_PREV_FIG_WPX',cur_w);
        end
    catch
    end


    % ---------------- optional autosize width ----------------
    autosize = true;
    if isfield(f,'autosize_width') && ~isempty(f.autosize_width)
        autosize = logical(f.autosize_width);
    end

    if autosize && isfield(cfg,'extent') && isstruct(cfg.extent)
        ex = cfg.extent;
        req = {'xmin','ymin','xmax','ymax'};
        ok = true;
        for k = 1:numel(req)
            if ~isfield(ex,req{k}) || isempty(ex.(req{k}))
                ok = false; break
            end
        end

        if ok
            W = double(ex.xmax) - double(ex.xmin);
            H = double(ex.ymax) - double(ex.ymin);
            if isfinite(W) && isfinite(H) && H ~= 0
                Wcb = 170;
                if isfield(f,'colorbar_allow_px') && ~isempty(f.colorbar_allow_px)
                    Wcb = double(f.colorbar_allow_px);
                end
                pos = get(fig,'Position');   % re-read (window manager may adjust)
                Hfig = double(pos(4));
                map_aspect = W / H;          % width/height in data units
                pos(3) = round(Hfig * map_aspect + Wcb);
                set(fig,'Position',pos);
                % If figure width changed, reset cached base axes position
                try
                    prev_w = getappdata(fig,'DCLAW_PREV_FIG_WPX');
                    cur_w  = get(fig,'Position'); cur_w = cur_w(3);
                    if isempty(prev_w) || ~isequal(prev_w, cur_w)
                        setappdata(fig,'DCLAW_BASE_AXPOS',[]);
                        setappdata(fig,'DCLAW_PREV_FIG_WPX',cur_w);
                    end
                catch
                end

            end
        end
    end

    % ---------------- reserve axes space for colorbar ----------------
    % This is the critical PT13-like behavior: shrink main axes width so the
    % colorbar + labels live OUTSIDE the plot panel.

    Wcb = 170;
    if isfield(f,'colorbar_allow_px') && ~isempty(f.colorbar_allow_px)
        Wcb = double(f.colorbar_allow_px);
    end
    if ~isfinite(Wcb) || Wcb <= 0
        return
    end

    ax = pick_main_axes(fig);    % robust, not gca
    %ax = gca;
    set(ax,'Units','normalized');

    % Cache the "base" axes position (before any shrink) once per figure
    basepos = [];
    try
        basepos = getappdata(fig,'DCLAW_BASE_AXPOS');
    catch
        basepos = [];
    end
    if isempty(basepos) || ~isnumeric(basepos) || numel(basepos) ~= 4
        basepos = get(ax,'Position');
        try, setappdata(fig,'DCLAW_BASE_AXPOS',basepos); catch, end
    end

    % Convert Wcb pixels to normalized fraction of figure width
    figpos = get(fig,'Position');           % pixels
    fig_w_px = double(figpos(3));
    if ~isfinite(fig_w_px) || fig_w_px <= 0
        return
    end
    allow_frac = Wcb / fig_w_px;

    % Apply shrink from base each time (idempotent)
    newpos = basepos;
    newpos(3) = max(0.05, basepos(3) - allow_frac);
    set(ax,'Position',newpos);

catch ME
    warning('apply_figure_config:failed','%s', ME.message);
end
end

function ax = pick_main_axes(fig)
axs = findall(fig,'Type','axes');
ax = [];
bestA = -inf;
for i = 1:numel(axs)
    try
        p = axs(i).Position;
        a = p(3)*p(4);
        % Prefer axes with surface content if possible
        hasSurf = ~isempty(findall(axs(i),'Type','surface'));
        score = a + 1e3*double(hasSurf);
        if score > bestA
            bestA = score;
            ax = axs(i);
        end
    catch
    end
end
if isempty(ax) || ~ishghandle(ax)
    ax = gca;
end
end
