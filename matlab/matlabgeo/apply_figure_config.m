function apply_figure_config(cfg)
%APPLY_FIGURE_CONFIG  Apply PlotType=15 figure + axes layout from cfg.figure.
%
% Adds support for:
%   cfg.figure.font.name
%   cfg.figure.font.size
%
% Behavior:
%   - Sets figure defaults (DefaultAxesFont*, DefaultTextFont*) for future objects
%   - Optionally also applies font to existing axes/text (recommended)

try
    fig = gcf;
    set(fig,'Units','pixels','Color','w','PaperPositionMode','auto');

    if ~isstruct(cfg) || ~isfield(cfg,'figure') || ~isstruct(cfg.figure)
        return
    end
    f = cfg.figure;

    % ===================== global figure font defaults =====================
    ff = getfield_default(f,'font',struct());
    fname = getfield_default(ff,'name',[]);
    fsize = getfield_default(ff,'size',[]);

    if ~isempty(fname)
        try
            set(fig,'DefaultAxesFontName',char(fname));
            set(fig,'DefaultTextFontName',char(fname));
        catch
        end
    end
    if ~isempty(fsize)
        try
            set(fig,'DefaultAxesFontSize',double(fsize));
            set(fig,'DefaultTextFontSize',double(fsize));
        catch
        end
    end

    % ALSO apply to existing objects (so you see it immediately)
    % This is important if other routines created axes/text before we set defaults,
    % or if they set explicit fonts.
    if ~isempty(fname) || ~isempty(fsize)
        apply_font_to_existing(fig, fname, fsize);
    end

    % ============================ figure sizing ============================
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

    % ======================= optional autosize width =======================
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
                pos = get(fig,'Position');
                Hfig = double(pos(4));
                map_aspect = W / H;
                pos(3) = round(Hfig * map_aspect + Wcb);
                set(fig,'Position',pos);
            end
        end
    end

    % =================== reserve axes space for colorbar ===================
    % =================== reserve axes space (labels + colorbar) ===================
    % Right reserve for colorbar axis (px)
    Wcb = 170;
    if isfield(f,'colorbar_allow_px') && ~isempty(f.colorbar_allow_px)
        Wcb = double(f.colorbar_allow_px);
    end

    % Left reserve for ylabel/ticks (px)
    Wleft = 0;
    if isfield(f,'axes_left_allow_px') && ~isempty(f.axes_left_allow_px)
        Wleft = double(f.axes_left_allow_px);
    end

    % Optional top/bottom reserves (px) to control whitespace
    Htop = 0;
    if isfield(f,'axes_top_allow_px') && ~isempty(f.axes_top_allow_px)
        Htop = double(f.axes_top_allow_px);
    end
    Hbot = 0;
    if isfield(f,'axes_bottom_allow_px') && ~isempty(f.axes_bottom_allow_px)
        Hbot = double(f.axes_bottom_allow_px);
    end

    % Sanitize
    if (~isfinite(Wcb)   || Wcb   < 0), Wcb   = 0; end
    if (~isfinite(Wleft) || Wleft < 0), Wleft = 0; end
    if (~isfinite(Htop)  || Htop  < 0), Htop  = 0; end
    if (~isfinite(Hbot)  || Hbot  < 0), Hbot  = 0; end

    if Wcb==0 && Wleft==0 && Htop==0 && Hbot==0
        return
    end

    ax = gca;
    set(ax,'Units','normalized');

    % Cache a baseline axes position once per figure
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

    figpos = get(fig,'Position');           % pixels
    fig_w_px = double(figpos(3));
    fig_h_px = double(figpos(4));
    if ~isfinite(fig_w_px) || fig_w_px <= 0 || ~isfinite(fig_h_px) || fig_h_px <= 0
        return
    end

    allow_frac_r = Wcb   / fig_w_px;
    allow_frac_l = Wleft / fig_w_px;
    allow_frac_t = Htop  / fig_h_px;
    allow_frac_b = Hbot  / fig_h_px;

    newpos = basepos;

    % shift right by left reserve; shrink width by left+right
    newpos(1) = min(0.95, basepos(1) + allow_frac_l);
    newpos(3) = max(0.05, basepos(3) - allow_frac_l - allow_frac_r);

    % shift up by bottom reserve; shrink height by top+bottom
    newpos(2) = min(0.95, basepos(2) + allow_frac_b);
    newpos(4) = max(0.05, basepos(4) - allow_frac_t - allow_frac_b);

    set(ax,'Position',newpos);

    % Optional: auto-pack vertically to the tight inset (helps remove extra whitespace)
    try
        drawnow;
        ti = ax.TightInset; % [L B R T] normalized
        % Keep X as-is (since we manage left/right), but pack Y using inset:
        y0 = max(newpos(2), ti(2));
        y1 = min(newpos(2)+newpos(4), 1 - ti(4));
        if y1 > y0 + 0.05
            newpos(2) = y0;
            newpos(4) = y1 - y0;
            set(ax,'Position',newpos);
        end
    catch
    end

catch ME
    warning('apply_figure_config:failed','%s', ME.message);
end
end

% -------------------------------------------------------------------------
function apply_font_to_existing(fig, fname, fsize)
% Apply to anything already created (axes + text)
try
    axs = findall(fig,'Type','axes');
    if ~isempty(fname)
        try, set(axs,'FontName',char(fname)); catch, end
    end
    if ~isempty(fsize)
        try, set(axs,'FontSize',double(fsize)); catch, end
    end
catch
end

try
    txt = findall(fig,'Type','text');
    if ~isempty(fname)
        try, set(txt,'FontName',char(fname)); catch, end
    end
    if ~isempty(fsize)
        try, set(txt,'FontSize',double(fsize)); catch, end
    end
catch
end
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
