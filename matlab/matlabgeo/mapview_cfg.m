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
axcfg = getfield_default(cfg,'axes',struct());
axh = gca;

% global font control (optional, but helps matching everything)
font_name = getfield_default(axcfg,'font_name',[]);
base_fs   = getfield_default(axcfg,'font_size',[]);
if ~isempty(font_name)
    try, set(axh,'FontName',char(string(font_name))); catch, end
end
if ~isempty(base_fs)
    try, set(axh,'FontSize',double(base_fs)); catch, end
end

if ~getfield_default(axcfg,'show_axes',true)
    axis off
else
    if ~getfield_default(axcfg,'show_ticks',true)
        set(axh,'XTick',[],'YTick',[]);
    end
    if getfield_default(axcfg,'show_labels',true)
        xlabel(getfield_default(axcfg,'xlabel','x'));
        ylabel(getfield_default(axcfg,'ylabel','y'));
    else
        xlabel(''); ylabel('');
    end
    set(axh,'Box', onoff(getfield_default(axcfg,'box',false)));

    % ensure axis labels match chosen font as well
    if ~isempty(font_name)
        try
            set(get(axh,'XLabel'),'FontName',char(string(font_name)));
            set(get(axh,'YLabel'),'FontName',char(string(font_name)));
        catch
        end
    end

    % ---- tick label formatting (optional; JSON-driven) ----
    tfcfg = getfield_default(axcfg,'tick_format',struct());
    if isstruct(tfcfg)
        apply_tick_format(axh, tfcfg);
    end
end

% ---- safe z for 3D text ----
z_text = safe_text_z();
clipopt = {'Clipping','off'};

% Helper: apply font to any text object we create
txtfont = {};
if ~isempty(font_name)
    txtfont = {'FontName', char(string(font_name))};
end

% ---- scalebar ----
sb = getfield_default(cfg,'scalebar',struct());
if getfield_default(sb,'show',false)
    L = getfield_default(sb,'length_m',[]);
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

        % scalebar text interpreter (optional, default 'none')
        sb_interp = char(string(getfield_default(sb,'interpreter','none')));
        if strcmpi(sb_interp,'none')
            txt = unicode_mathify(txt);
        end

        text(xs+dx, ys+dy, z_text, txt, ...
            'FontSize', fs, 'Color','k', ...
            'Interpreter', sb_interp, ...
            'VerticalAlignment','bottom','HorizontalAlignment','left', ...
            txtfont{:}, clipopt{:});
    end
end

% ---- textblocks ----
lbl = getfield_default(cfg,'textblocks', getfield_default(cfg,'labels',struct()));

% -------------------------------------------------------------------------
% time label (uses base t if available)
lt = getfield_default(lbl,'time',struct());
if getfield_default(lt,'show',false)
    t = [];
    try, t = evalin('base','t'); catch, t = []; end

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

        % interpreter controls font consistency: default 'tex'
        t_interp = char(string(getfield_default(lt,'interpreter','tex')));

        % default: no italics (keeps fonts consistent)
        t_prefix = char(string(getfield_default(lt,'prefix','t = ')));

        line1 = sprintf('%s%02.0f:%02.0f:%02.0f', t_prefix, h, m, s);
        lines = {line1};

        if getfield_default(lt,'show_hms_caption',false)
            lines{end+1} = '(hr:min:sec)';
        end

        if strcmpi(t_interp,'none')
            for j = 1:numel(lines)
                lines{j} = unicode_mathify(lines{j});
            end
        end

        text(xt, yt, z_text, lines, ...
            'FontSize', fs, 'Color', col, ...
            'Interpreter', t_interp, ...
            'VerticalAlignment','top','HorizontalAlignment','left', ...
            txtfont{:}, clipopt{:});
    end
end

% -------------------------------------------------------------------------
% params block
lp = getfield_default(lbl,'params',struct());
if getfield_default(lp,'show',false)

    lines = getfield_default(lp,'lines',[]);
    if ~isempty(lines)

        fs     = getfield_default(lp,'font_size',24);
        col    = getfield_default(lp,'color','k');
        anchor = getfield_default(lp,'anchor','upper_right');
        xoff   = getfield_default(lp,'x_offset_frac',0.20) * W;
        yoff   = getfield_default(lp,'y_offset_frac',0.16) * H;
        [xp, yp] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

        interp = char(string(getfield_default(lp,'interpreter','tex')));

        % normalize to cellstr
        if isstring(lines), lines = cellstr(lines); end
        if ~iscell(lines),  lines = cellstr(lines); end

        % If interpreter is none, translate TeX-ish markup to Unicode
        if strcmpi(interp,'none')
            for j = 1:numel(lines)
                lines{j} = unicode_mathify(lines{j});
            end
        end

        text(xp, yp, z_text, cellstr(lines), ...
            'FontSize', fs, 'Color', col, ...
            'Interpreter', interp, ...
            'VerticalAlignment','top','HorizontalAlignment','left', ...
            txtfont{:}, clipopt{:});
    end
end

% ---- CRS block ----
lc = getfield_default(lbl,'crs',struct());
if getfield_default(lc,'show',false)

    fs     = getfield_default(lc,'font_size',12);
    col    = getfield_default(lc,'color',[0.25 0.25 0.25]);
    anchor = getfield_default(lc,'anchor','lower_left');
    xoff   = getfield_default(lc,'x_offset_frac',0.02) * W;
    yoff   = getfield_default(lc,'y_offset_frac',0.03) * H;
    [xc, yc] = anchored_point(anchor, x1,x2,y1,y2, xoff, yoff);

    interp = char(string(getfield_default(lc,'interpreter','none')));

    % Prefer explicit text; else use cfg.crs
    txt = char(string(getfield_default(lc,'text','')));
    if isempty(txt)
        crs = char(string(getfield_default(cfg,'crs','')));
        if ~isempty(crs)
            txt = ['CRS: ', crs];
        end
    end

    if ~isempty(txt)
        text(xc, yc, z_text, txt, ...
            'FontSize', fs, 'Color', col, ...
            'Interpreter', interp, ...
            'VerticalAlignment','bottom','HorizontalAlignment','left', clipopt{:});
    end
end


hold off


end

% ============================== helpers ==================================

function apply_tick_format(axh, tfcfg)
% Supports tfcfg.mode:
%   "plain"  : do nothing
%   "usgs"   : common-prefix superscript grouping (cartographic style)
%   "printf" : sprintf-based formatting

if nargin < 1 || isempty(axh) || ~ishghandle(axh), axh = gca; end
if nargin < 2 || ~isstruct(tfcfg), tfcfg = struct(); end

mode = lower(string(getfield_default(tfcfg,'mode','plain')));

switch mode
    case "plain"
        return

    case "usgs"
        dg = double(getfield_default(tfcfg,'group_digits',3));
        sep = char(string(getfield_default(tfcfg,'group_separator',''))); % e.g. '\,' or ''
        interp = char(string(getfield_default(tfcfg,'interpreter','tex')));
        try, set(axh,'TickLabelInterpreter',interp); catch, end

        xt = get(axh,'XTick'); yt = get(axh,'YTick');
        set(axh,'XTickLabel', compute_usgs_labels(xt, dg, sep, tfcfg));
        set(axh,'YTickLabel', compute_usgs_labels(yt, dg, sep, tfcfg));

    case "printf"
        fmt = char(string(getfield_default(tfcfg,'fmt','%.0f')));
        interp = char(string(getfield_default(tfcfg,'interpreter','none')));
        try, set(axh,'TickLabelInterpreter',interp); catch, end

        round_to_int = logical(getfield_default(tfcfg,'round_to_int',true));

        xt = get(axh,'XTick'); yt = get(axh,'YTick');
        if round_to_int
            xt = round(xt); yt = round(yt);
        end

        xlab = arrayfun(@(v) sprintf(fmt, v), xt, 'UniformOutput', false);
        ylab = arrayfun(@(v) sprintf(fmt, v), yt, 'UniformOutput', false);

        set(axh,'XTickLabel', xlab);
        set(axh,'YTickLabel', ylab);

    otherwise
        error('mapview_cfg: axes.tick_format.mode "%s" is not supported. Use "plain", "usgs", or "printf".', mode);
end
end

function labels = compute_usgs_labels(values, dg, sep, tfcfg)
n = numel(values);
labels = cell(n,1);
if n == 0, return; end

vs = round(values);

% Split each tick into digit groups WITHOUT padding:
splits = cell(n,1);
for i = 1:n
    s = sprintf('%d', abs(vs(i)));

    L = numel(s);
    rem_len = mod(L, dg);
    if rem_len == 0
        rem_len = dg;
    end

    G = {};
    G{end+1} = s(1:rem_len); %#ok<AGROW>
    k = rem_len + 1;
    while k <= L
        G{end+1} = s(k:k+dg-1); %#ok<AGROW>
        k = k + dg;
    end

    splits{i} = G;
end

% Find common leading groups
ng = numel(splits{1});
common = true(1,ng);
for g = 1:ng
    ok = true;
    for i = 1:n
        if numel(splits{i}) < g
            ok = false; break
        end
    end
    if ~ok
        common(g:end) = false;
        break
    end

    v0 = splits{1}{g};
    for i = 2:n
        if ~strcmp(splits{i}{g}, v0)
            common(g) = false;
            break
        end
    end
    if ~common(g), break; end
end

% Default: never superscript the first group (TeX base issue)
sup_first = logical(getfield_default(tfcfg,'superscript_first_group',false));
if ~sup_first && numel(common) >= 1
    common(1) = false;
end

for i = 1:n
    G = splits{i};
    parts = cell(1,numel(G));
    for g = 1:numel(G)
        if g <= numel(common) && common(g)
            parts{g} = ['^{', G{g}, '}'];
        else
            parts{g} = G{g};
        end
    end

    body = strjoin(parts, sep);

    if vs(i) < 0
        body = ['-', body];
    end

    labels{i} = body;
end
end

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

function out = unicode_mathify(in)
%UNICODE_MATHIFY Convert a small subset of TeX/LaTeX-ish markup to Unicode.
% Intended ONLY when Interpreter="none".

if isempty(in)
    out = in;
    return
end
if isstring(in), in = char(in); end
out = in;

pairs = {
    '\approx', '≈'
    '\times',  '×'
    '\cdot',   '·'
    '\pm',     '±'
    '\leq',    '≤'
    '\geq',    '≥'
    '\neq',    '≠'
    '\to',     '→'
    '\rho',    'ρ'
    '\alpha',  'α'
    '\beta',   'β'
    '\gamma',  'γ'
    '\delta',  'δ'
    '\Delta',  'Δ'
    '\mu',     'μ'
    '\sigma',  'σ'
    '\phi',    'φ'
    '\eta',    'η'
    '\kappa',  'κ'
    '\nu',     'ν'
    '\pi',     'π'
    '\theta',  'θ'
    '\lambda', 'λ'
    '\Omega',  'Ω'
    '\omega',  'ω'
    '\epsilon','ε'
};
for i = 1:size(pairs,1)
    out = strrep(out, pairs{i,1}, pairs{i,2});
end

out = strrep(out, '\,', ' ');
out = strrep(out, '\ ', ' ');
out = strrep(out, 'M m', 'Mm');

out = replace_braced(out, 'sup');
out = replace_braced(out, 'sub');
out = replace_single(out, 'sup');
out = replace_single(out, 'sub');
end

function s = replace_braced(s, kind)
if strcmp(kind,'sup')
    pat = '\^\{([^}]*)\}';
else
    pat = '_\{([^}]*)\}';
end

while true
    [tok, st, en] = regexp(s, pat, 'tokens', 'start', 'end', 'once');
    if isempty(st), break; end
    content = tok{1};
    if strcmp(kind,'sup')
        rep = map_to_unicode(content, true);
    else
        rep = map_to_unicode(content, false);
    end
    s = [s(1:st-1), rep, s(en+1:end)];
end
end

function s = replace_single(s, kind)
if strcmp(kind,'sup')
    pat = '\^([^\s])';
else
    pat = '_([^\s])';
end

while true
    [tok, st, en] = regexp(s, pat, 'tokens', 'start', 'end', 'once');
    if isempty(st), break; end
    content = tok{1};
    if strcmp(kind,'sup')
        rep = map_to_unicode(content, true);
    else
        rep = map_to_unicode(content, false);
    end
    s = [s(1:st-1), rep, s(en+1:end)];
end
end

function out = map_to_unicode(in, is_sup)
if isempty(in), out = ''; return; end
if isstring(in), in = char(in); end
in = regexprep(in, '\s+', '');

if is_sup
    keys = {'0','1','2','3','4','5','6','7','8','9','+','-','(',')','n','i'};
    vals = {'⁰','¹','²','³','⁴','⁵','⁶','⁷','⁸','⁹','⁺','⁻','⁽','⁾','ⁿ','ⁱ'};
else
    keys = {'0','1','2','3','4','5','6','7','8','9','+','-','(',')','a','e','o','x','i','r','u','v'};
    vals = {'₀','₁','₂','₃','₄','₅','₆','₇','₈','₉','₊','₋','₍','₎','ₐ','ₑ','ₒ','ₓ','ᵢ','ᵣ','ᵤ','ᵥ'};
end

mp = containers.Map(keys, vals);

out = '';
chars = cellstr(regexp(in, '.', 'match'));
for k = 1:numel(chars)
    c = chars{k};
    if isKey(mp, c)
        out = [out, mp(c)]; %#ok<AGROW>
    else
        out = [out, c]; %#ok<AGROW>
    end
end
end
