function plot_gauges_cfg(cfg, varargin)
%PLOT_GAUGES_CFG Plot gauge locations from setgauges*.data and/or JSON config.
%
% Usage:
%   plot_gauges_cfg(cfg)
%   plot_gauges_cfg(cfg, 'Parent', ax)   % optional
%
% cfg.gauges fields (all optional):
%   show (bool) default true
%   source: "auto"|"file"|"json"|"both"  default "auto"
%   file: "auto"|filename               default "auto"
%   z (scalar)                          default zlim upper + margin
%   default_label_offset [dx dy]        default [500 500]
%   label_offsets_by_id struct/map      default empty
%   marker_inner / marker_outer / label styling
%   items: array of {id,x,y,label,label_offset}

ax = gca;
if ~isempty(varargin)
    for k = 1:2:numel(varargin)
        if strcmpi(varargin{k},'Parent')
            ax = varargin{k+1};
        end
    end
end

gcfg = struct();
if isfield(cfg,'gauges') && isstruct(cfg.gauges)
    gcfg = cfg.gauges;
end

if getfield_default(gcfg,'show',true) == false
    return
end

source = lower(string(getfield_default(gcfg,'source','auto')));

% Decide whether to use file/json
use_file = (source=="auto") || (source=="file") || (source=="both");
use_json = (source=="auto") || (source=="json") || (source=="both");

% Determine Z
z_user = getfield_default(gcfg,'z',[]);
if isempty(z_user)
    zl = zlim(ax);
    if ~all(isfinite(zl)) || zl(1)==zl(2)
        z_user = 0;
    else
        z_user = zl(2) + 0.02*(zl(2)-zl(1));
    end
end
z = z_user;

% Styling defaults
dlo = getfield_default(gcfg,'default_label_offset',[500 500]);

mi = getfield_default(gcfg,'marker_inner',struct());
mo = getfield_default(gcfg,'marker_outer',struct());
lb = getfield_default(gcfg,'label',struct());

mi_marker = getfield_default(mi,'marker','.');
mi_size   = getfield_default(mi,'size',18);
mi_color  = getfield_default(mi,'color','w');

mo_marker = getfield_default(mo,'marker','o');
mo_size   = getfield_default(mo,'size',8);
mo_color  = getfield_default(mo,'color','k');
mo_lw     = getfield_default(mo,'line_width',1);

lb_fs     = getfield_default(lb,'font_size',15);
lb_color  = getfield_default(lb,'color','k');
lb_bg     = getfield_default(lb,'background','none');
lb_margin = getfield_default(lb,'margin',2);

% label offsets by id (optional)
offset_by_id = [];
if isfield(gcfg,'label_offsets_by_id')
    offset_by_id = gcfg.label_offsets_by_id;
end

hold(ax,'on');

% ---- file gauges ----
if use_file
    f = getfield_default(gcfg,'file','auto');
    [G, ok] = read_setgauges_auto(f);
    if ok && ~isempty(G)
        plot_gauge_table(ax, G, z, dlo, offset_by_id, ...
            mi_marker, mi_size, mi_color, ...
            mo_marker, mo_size, mo_color, mo_lw, ...
            lb_fs, lb_color, lb_bg, lb_margin);
    end
end

% ---- json gauges (extras/overrides) ----
if use_json
    if isfield(gcfg,'items') && ~isempty(gcfg.items)
        J = normalize_json_gauges(gcfg.items);
        if ~isempty(J)
            plot_gauge_table(ax, J, z, dlo, offset_by_id, ...
                mi_marker, mi_size, mi_color, ...
                mo_marker, mo_size, mo_color, mo_lw, ...
                lb_fs, lb_color, lb_bg, lb_margin);
        end
    end
end

hold(ax,'off');

end

% ======================================================================

function plot_gauge_table(ax, G, z, dlo, offset_by_id, mi_marker, mi_size, mi_color, mo_marker, mo_size, mo_color, mo_lw, lb_fs, lb_color, lb_bg, lb_margin)
% G: struct array with fields id, x, y, label(optional)

for i = 1:numel(G)
    x = G(i).x; y = G(i).y;

    plot3(ax, x, y, z, mi_marker, 'MarkerSize', mi_size, 'Color', mi_color);
    plot3(ax, x, y, z, mo_marker, 'MarkerSize', mo_size, 'Color', mo_color, 'LineWidth', mo_lw);

    % label + offset
    if isfield(G(i),'label') && ~isempty(G(i).label)
        lbl = string(G(i).label);
    else
        lbl = string(G(i).id);
    end

    off = dlo;
    if isfield(G(i),'label_offset') && ~isempty(G(i).label_offset)
        off = G(i).label_offset;
    else
        % optional per-id override map/struct
        off2 = lookup_offset(offset_by_id, G(i).id);
        if ~isempty(off2)
            off = off2;
        end
    end

    ht = text(ax, x + off(1), y + off(2), z, char(lbl), ...
        'FontSize', lb_fs, 'Color', lb_color, 'Clipping','off');

    if ~strcmpi(lb_bg,'none')
        set(ht,'BackgroundColor', lb_bg, 'Margin', lb_margin);
    end
end

end

function off = lookup_offset(m, id)
off = [];
if isempty(m), return; end

% allow struct with numeric fieldnames as strings, or containers.Map
try
    if isa(m,'containers.Map')
        key = string(id);
        if isKey(m, key), off = m(key); end
    elseif isstruct(m)
        key = char(string(id));
        if isfield(m, key), off = m.(key); end
    end
catch
    off = [];
end
end

function [G, ok] = read_setgauges_auto(file_setting)
% Returns struct array with id,x,y. ok=true if file read succeeded.

G = struct('id',{},'x',{},'y',{});
ok = false;

fname = '';
if isstring(file_setting) || ischar(file_setting)
    file_setting = char(file_setting);
end

if strcmpi(file_setting,'auto')
    d = dir('setgauges*.data');
    if isempty(d)
        return
    end
    % choose newest
    [~,ix] = max([d.datenum]);
    fname = d(ix).name;
else
    fname = file_setting;
end

if ~exist(fname,'file')
    return
end

try
    % robust parse: skip comment/header lines, then read first integer
    fid = fopen(fname,'r');
    if fid < 0, return; end

    % read all lines, keep those starting with a number
    lines = {};
    while true
        tline = fgetl(fid);
        if ~ischar(tline), break; end
        tline = strtrim(tline);
        if isempty(tline) || startsWith(tline,'#'), continue; end
        lines{end+1,1} = tline; %#ok<AGROW>
    end
    fclose(fid);

    if isempty(lines), ok = true; return; end

    % first numeric token of first non-comment line = ngauges
    ng = sscanf(lines{1},'%d',1);
    if isempty(ng) || ng<=0
        ok = true;
        return
    end

    % next ng lines are gauges: id x y t1 t2
    nread = min(ng, numel(lines)-1);
    G(nread) = struct('id',[],'x',[],'y',[]); %#ok<AGROW>
    for i = 1:nread
        vals = sscanf(lines{1+i},'%f');
        if numel(vals) >= 3
            G(i).id = vals(1);
            G(i).x  = vals(2);
            G(i).y  = vals(3);
        end
    end

    ok = true;
catch
    ok = false;
end

end

function J = normalize_json_gauges(items)
% Accepts array of structs from jsondecode; returns struct array id,x,y,label,label_offset?
J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
try
    if isstruct(items)
        items = num2cell(items);
    end
    if iscell(items)
        for i = 1:numel(items)
            it = items{i};
            if ~isstruct(it), continue; end
            if ~isfield(it,'x') || ~isfield(it,'y') || ~isfield(it,'id'), continue; end
            s.id = it.id;
            s.x  = it.x;
            s.y  = it.y;
            if isfield(it,'label'), s.label = it.label; else, s.label = []; end
            if isfield(it,'label_offset'), s.label_offset = it.label_offset; else, s.label_offset = []; end
            J(end+1) = s; %#ok<AGROW>
        end
    end
catch
    J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
end
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
