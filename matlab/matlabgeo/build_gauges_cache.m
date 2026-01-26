function G = build_gauges_cache(cfg)
%BUILD_GAUGES_CACHE Precompute gauge plotting table from cfg + setgauges*.data.
%
% Returns struct G with fields:
%   show (logical)
%   x,y,dx,dy (double column vectors)
%   id,label  (cellstr)
%   z (scalar)
%   style (struct)

gcfg = struct();
if isfield(cfg,'gauges') && isstruct(cfg.gauges)
    gcfg = cfg.gauges;
end

G = struct('show',false);

% default: try to show, but if no gauges found -> show=false
G.show = getfield_default(gcfg,'show',true);
if ~G.show
    return
end

source = lower(string(getfield_default(gcfg,'source','auto')));

% If user provided JSON gauge items, treat "auto" as "both"
has_json_items = isfield(gcfg,'items') && ~isempty(gcfg.items);
if source=="auto" && has_json_items
    source = "both";
end

use_file = (source=="auto") || (source=="file") || (source=="both");
use_json = (source=="auto") || (source=="json") || (source=="both");

% ---- styling ----
G.z = getfield_default(gcfg,'z',39000);

G.style.marker_inner = getfield_default(gcfg,'marker_inner', struct('marker','.', 'size',18, 'color','w'));
G.style.marker_outer = getfield_default(gcfg,'marker_outer', struct('marker','o', 'size',8,  'color','k', 'line_width',1));
G.style.label        = getfield_default(gcfg,'label',        struct('font_size',15,'color','k','background','none','margin',2));

dlo          = getfield_default(gcfg,'default_label_offset',[500 500]);
offset_by_id = getfield_default(gcfg,'label_offsets_by_id', struct());

% ---- assemble gauge items with override-by-id semantics ----
% Rule:
%   1) start with file gauges (if any)
%   2) apply JSON items on top:
%        - if same id exists, override x/y/label/label_offset if provided
%        - if id is new, append

items = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
id_index = containers.Map('KeyType','char','ValueType','double');

% --- helper to canonicalize id into a map key ---
idkey = @(v) char(string(v));   % works for numeric or string ids

% 1) file gauges first
if use_file
    f = getfield_default(gcfg,'file','auto');  % expects gcfg.file
    [F, ok] = read_setgauges_auto(f);
    if ok && ~isempty(F)
        for i = 1:numel(F)
            it = struct();
            it.id = F(i).id;
            it.x  = F(i).x;
            it.y  = F(i).y;
            it.label = char(string(F(i).id));   % default label = id
            it.label_offset = [];               % defer to default/by_id later

            items(end+1) = it; %#ok<AGROW>
            id_index(idkey(it.id)) = numel(items);
        end
    end
end

% 2) JSON items override / append
if use_json && isfield(gcfg,'items') && ~isempty(gcfg.items)
    J = normalize_json_gauges(gcfg.items);

    for j = 1:numel(J)
        key = idkey(J(j).id);

        if isKey(id_index, key)
            % override existing entry
            k = id_index(key);

            % x/y: override only if provided/non-empty
            if isfield(J(j),'x') && ~isempty(J(j).x), items(k).x = J(j).x; end
            if isfield(J(j),'y') && ~isempty(J(j).y), items(k).y = J(j).y; end

            % label: override only if provided/non-empty
            if isfield(J(j),'label') && ~isempty(J(j).label)
                items(k).label = char(string(J(j).label));
            end

            % label_offset: override only if provided/non-empty
            if isfield(J(j),'label_offset') && ~isempty(J(j).label_offset)
                items(k).label_offset = J(j).label_offset;
            end

        else
            % append new item
            items(end+1) = J(j); %#ok<AGROW>
            id_index(key) = numel(items);
        end
    end
end

if isempty(items)
    G.show = false;
    return
end

% ---- convert to columns + offsets ----
n = numel(items);
G.id    = cell(n,1);
G.label = cell(n,1);
G.x     = zeros(n,1);
G.y     = zeros(n,1);
G.dx    = zeros(n,1);
G.dy    = zeros(n,1);

for i = 1:n
    G.id{i} = char(string(items(i).id));
    G.x(i)  = items(i).x;
    G.y(i)  = items(i).y;

    if isfield(items(i),'label') && ~isempty(items(i).label)
        G.label{i} = char(string(items(i).label));
    else
        G.label{i} = char(string(items(i).id));
    end

    off = dlo;

    if isfield(items(i),'label_offset') && ~isempty(items(i).label_offset)
        off = items(i).label_offset;
    else
        off2 = lookup_offset(offset_by_id, items(i).id);
        if ~isempty(off2), off = off2; end
    end

    G.dx(i) = off(1);
    G.dy(i) = off(2);
end

end


% ---------------- helpers ----------------

function [G, ok] = read_setgauges_auto(file_setting)
G = struct('id',{},'x',{},'y',{});
ok = false;

if isstring(file_setting) || ischar(file_setting)
    file_setting = char(file_setting);
end

% choose file
if strcmpi(file_setting,'auto')
    d = dir('setgauges*.data');
    if isempty(d), return; end
    [~,ix] = max([d.datenum]);
    fname = d(ix).name;
else
    fname = file_setting;
end

if ~exist(fname,'file'), return; end

try
    fid = fopen(fname,'r');
    if fid < 0, return; end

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

    ng = sscanf(lines{1},'%d',1);
    if isempty(ng) || ng<=0
        ok = true;
        return
    end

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
J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
try
    if isstruct(items), items = num2cell(items); end
    if ~iscell(items), return; end
    for i = 1:numel(items)
        it = items{i};
        if ~isstruct(it), continue; end
        if ~isfield(it,'id') || ~isfield(it,'x') || ~isfield(it,'y'), continue; end
        s.id = it.id;
        s.x  = it.x;
        s.y  = it.y;
        s.label = getfield_default(it,'label',[]);
        s.label_offset = getfield_default(it,'label_offset',[]);
        J(end+1) = s; %#ok<AGROW>
    end
catch
    J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
end
end

function off = lookup_offset(m, id)
off = [];
if isempty(m), return; end
try
    if isa(m,'containers.Map')
        key = string(id);
        if isKey(m,key), off = m(key); end
    elseif isstruct(m)
        key = char(string(id));
        if isfield(m,key), off = m.(key); end
    end
catch
    off = [];
end
end

function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
