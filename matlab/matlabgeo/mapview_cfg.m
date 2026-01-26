function mapview_cfg(cfg)
%MAPVIEW_CFG Apply map extents + overlays driven by cfg struct.
% Strict-ish: requires cfg.extent. Everything else optional.

% ---- require extent ----
if ~isstruct(cfg) || ~isfield(cfg,'extent') || ~all(isfield(cfg.extent, {'xmin','ymin','xmax','ymax'}))
    warning('mapview_cfg: cfg.extent{xmin,ymin,xmax,ymax} required.');
    return
end

x1 = cfg.extent.xmin; y1 = cfg.extent.ymin;
x2 = cfg.extent.xmax; y2 = cfg.extent.ymax;

% expose for provenance
assignin('base','x1',x1); assignin('base','x2',x2);
assignin('base','y1',y1); assignin('base','y2',y2);

W = x2 - x1;
H = y2 - y1;

% ---- view/axes ----
axis([x1 x2 y1 y2]);
set(gca,'DataAspectRatio',[1 1 1]);
hold on

viewcfg = getfield_default(cfg,'view',struct());
if getfield_default(viewcfg,'topdown',false)
    view(2);
end

% ---- safe z for 3D text ----
zl = zlim(gca);
if ~all(isfinite(zl)) || zl(1)==zl(2)
    z_text = 0;
else
    z_text = zl(2) + 0.02*(zl(2)-zl(1));
end
clipopt = {'Clipping','off'};

% ---- axes appearance ----
axcfg = getfield_default(cfg,'axes',struct());
if ~getfield_default(axcfg,'show_axes',true)
    axis off
else
    if ~getfield_default(axcfg,'show_ticks',true)
        set(gca,'XTick',[],'YTick',[]);
    end
    if getfield_default(axcfg,'show_labels',true)
        xlabel(getfield_default(axcfg,'xlabel','x'));
        ylabel(getfield_default(axcfg,'ylabel','y'));
    else
        xlabel(''); ylabel('');
    end
    set(gca,'Box', onoff(getfield_default(axcfg,'box',false)));
end

% ---- scalebar ----
sbcfg = getfield_default(cfg,'scalebar',struct());
if getfield_default(sbcfg,'show',false)
    L  = sbcfg.length_m;
    lw = getfield_default(sbcfg,'line_width',4);
    fs = getfield_default(sbcfg,'font_size',24);

    xs = x1 + getfield_default(sbcfg,'x_offset_m',500);
    ys = y1 + getfield_default(sbcfg,'y_offset_m',500);
    xe = xs + L;

    plot3([xs xe],[ys ys],[z_text z_text],'k-','LineWidth',lw);

    txt = getfield_default(sbcfg,'text',sprintf('%.0f m',L));
    dx  = getfield_default(sbcfg,'text_dx_m',400);
    dy  = getfield_default(sbcfg,'text_dy_m',300);

    text(xs+dx, ys+dy, z_text, txt, ...
        'FontSize', fs, 'Color','k', ...
        'VerticalAlignment','bottom','HorizontalAlignment','left', clipopt{:});
end

% ---- labels blocks ----
lbl = getfield_default(cfg,'labels',struct());

% time
lt = getfield_default(lbl,'time',struct());
if getfield_default(lt,'show',false)
    fs = getfield_default(lt,'font_size',24);
    col = getfield_default(lt,'color','k');
    anchor = getfield_default(lt,'anchor','upper_right');
    xoff = getfield_default(lt,'x_offset_frac',0.20) * W;
    yoff = getfield_default(lt,'y_offset_frac',0.06) * H;
    [xt, yt] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

    % 't' is in caller workspace (Clawpack) — assume it exists
    hours   = floor(t/3600);
    minutes = floor((t - 3600*hours)/60);
    seconds = t - 3600*hours - 60*minutes;

    lines = {sprintf('\\it t = %02.0f:%02.0f:%02.0f', hours, minutes, seconds)};
    if getfield_default(lt,'show_hms_caption',false)
        lines{end+1} = '(hr:min:sec)';
    end

    text(xt, yt, z_text, lines, ...
        'FontSize', fs, 'Color', col, ...
        'VerticalAlignment','top','HorizontalAlignment','left', clipopt{:});
end

% params
lp = getfield_default(lbl,'params',struct());
if getfield_default(lp,'show',false) && isfield(lp,'lines') && ~isempty(lp.lines)
    fs    = getfield_default(lp,'font_size',24);
    col   = getfield_default(lp,'color','k');
    interp = getfield_default(lp,'interpreter','latex');
    anchor = getfield_default(lp,'anchor','upper_right');
    xoff  = getfield_default(lp,'x_offset_frac',0.20) * W;
    yoff  = getfield_default(lp,'y_offset_frac',0.16) * H;
    [xp, yp] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

    block = cellstr(lp.lines);
    text(xp, yp, z_text, block, ...
        'FontSize', fs, 'Color', col, ...
        'Interpreter', interp, ...
        'VerticalAlignment','top','HorizontalAlignment','left', clipopt{:});
end

hold off
end


% ---------------- local helpers ----------------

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
