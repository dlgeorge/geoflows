function mapview_cfg(cfg)
%MAPVIEW_CFG Apply map extents + overlays driven by cfg struct.
% Requires cfg.extent{xmin,ymin,xmax,ymax}. Everything else optional.
%
% NOTE: Figure sizing should be done elsewhere (e.g., apply_figure_config).

% ---- extent (required) ----
ex = getfield_default(cfg,'extent',struct());
req = {'xmin','ymin','xmax','ymax'};
if ~all(isfield(ex,req))
    warning('mapview_cfg: cfg.extent{xmin,ymin,xmax,ymax} required.');
    return
end

x1 = ex.xmin; y1 = ex.ymin;
x2 = ex.xmax; y2 = ex.ymax;

% expose for provenance
assignin('base','x1',x1); assignin('base','x2',x2);
assignin('base','y1',y1); assignin('base','y2',y2);

W = x2 - x1;
H = y2 - y1;

% ---- apply axes + aspect ----
axis([x1 x2 y1 y2]);
set(gca,'DataAspectRatio',[1 1 1]);
hold on

% ---- view ----
if getfield_default(getfield_default(cfg,'view',struct()),'topdown',false)
    view(2);
end

% ---- axes appearance ----
ax = getfield_default(cfg,'axes',struct());
if ~getfield_default(ax,'show_axes',true)
    axis off
else
    if ~getfield_default(ax,'show_ticks',true)
        set(gca,'XTick',[],'YTick',[]);
    end
    if getfield_default(ax,'show_labels',true)
        xlabel(getfield_default(ax,'xlabel','x'));
        ylabel(getfield_default(ax,'ylabel','y'));
    else
        xlabel(''); ylabel('');
    end
    set(gca,'Box', onoff(getfield_default(ax,'box',false)));
end

% ---- safe z for 3D text ----
z_text = safe_text_z();

clipopt = {'Clipping','off'};

% ---- scalebar ----
sb = getfield_default(cfg,'scalebar',struct());
if getfield_default(sb,'show',false)
    L  = getfield_default(sb,'length_m',[]);
    if ~isempty(L)
        lw = getfield_default(sb,'line_width',4);
        fs = getfield_default(sb,'font_size',24);

        xs = x1 + getfield_default(sb,'x_offset_m',500);
        ys = y1 + getfield_default(sb,'y_offset_m',500);
        xe = xs + L;

        plot3([xs xe],[ys ys],[z_text z_text],'k-','LineWidth',lw);

        txt = getfield_default(sb,'text',sprintf('%.0f m',L));
        dx  = getfield_default(sb,'text_dx_m',400);
        dy  = getfield_default(sb,'text_dy_m',300);

        text(xs+dx, ys+dy, z_text, txt, ...
            'FontSize', fs, 'Color','k', ...
            'VerticalAlignment','bottom','HorizontalAlignment','left', clipopt{:});
    end
end

% ---- labels ----
lbl = getfield_default(cfg,'labels',struct());

% time label (uses base t if available)
lt = getfield_default(lbl,'time',struct());
if getfield_default(lt,'show',false)
    t = [];
    try
        t = evalin('base','t');
    catch
        t = [];
    end

    if ~isempty(t) && isfinite(t)
        fs     = getfield_default(lt,'font_size',24);
        col    = getfield_default(lt,'color','k');
        anchor = getfield_default(lt,'anchor','upper_right');
        xoff   = getfield_default(lt,'x_offset_frac',0.20) * W;
        yoff   = getfield_default(lt,'y_offset_frac',0.06) * H;
        [xt, yt] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

        h = floor(t/3600);
        m = floor((t - 3600*h)/60);
        s = t - 3600*h - 60*m;

        lines = {sprintf('\\it t = %02.0f:%02.0f:%02.0f', h, m, s)};
        if getfield_default(lt,'show_hms_caption',false)
            lines{end+1} = '(hr:min:sec)';
        end

        text(xt, yt, z_text, lines, ...
            'FontSize', fs, 'Color', col, ...
            'VerticalAlignment','top','HorizontalAlignment','left', clipopt{:});
    end
end

% params block
lp = getfield_default(lbl,'params',struct());
if getfield_default(lp,'show',false)
    lines = getfield_default(lp,'lines',[]);
    if ~isempty(lines)
        fs     = getfield_default(lp,'font_size',24);
        col    = getfield_default(lp,'color','k');
        interp = getfield_default(lp,'interpreter','latex');
        anchor = getfield_default(lp,'anchor','upper_right');
        xoff   = getfield_default(lp,'x_offset_frac',0.20) * W;
        yoff   = getfield_default(lp,'y_offset_frac',0.16) * H;
        [xp, yp] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

        text(xp, yp, z_text, cellstr(lines), ...
            'FontSize', fs, 'Color', col, ...
            'Interpreter', interp, ...
            'VerticalAlignment','top','HorizontalAlignment','left', clipopt{:});
    end
end

hold off
end


% ---------------- helpers ----------------

function z = safe_text_z()
zl = zlim(gca);
if ~all(isfinite(zl)) || zl(1)==zl(2)
    z = 0;
else
    z = zl(2) + 0.02*(zl(2)-zl(1));
end
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end

function s = onoff(tf)
if tf, s = 'on'; else, s = 'off'; end
end

function [x, y] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff)
switch lower(anchor)
    case 'upper_right'
        x = x2 - xoff;  y = y2 - yoff;
    case 'upper_left'
        x = x1 + xoff;  y = y2 - yoff;
    case 'lower_right'
        x = x2 - xoff;  y = y1 + yoff;
    case 'lower_left'
        x = x1 + xoff;  y = y1 + yoff;
    otherwise
        x = x2 - xoff;  y = y2 - yoff;
end
end
