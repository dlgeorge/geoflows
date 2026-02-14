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

% --- source selection ---
source = lower(string(getfield_default(gcfg,'source','auto')));

% accept synonyms
switch source
    case "setgauges"
        source = "file";
    case "config"
        source = "json";
end

has_json_items = isfield(gcfg,'items') && ~isempty(gcfg.items);

% In "auto": always try file gauges; also include JSON items if present
use_file = (source=="auto") || (source=="file") || (source=="both");
use_json = (source=="json") || (source=="both") || ((source=="auto") && has_json_items);

% --- styling ---
G.z = getfield_default(gcfg,'z',39000);

G.style.marker_inner = getfield_default(gcfg,'marker_inner', struct('marker','.', 'size',18, 'color','w'));
G.style.marker_outer = getfield_default(gcfg,'marker_outer', struct('marker','o', 'size',8,  'color','k', 'line_width',1));
G.style.label        = getfield_default(gcfg,'label',        struct('font_size',15,'color','k','background','none','margin',2));

dlo          = getfield_default(gcfg,'default_label_offset',[500 500]);
offset_by_id = getfield_default(gcfg,'label_offsets_by_id', struct());

% --- assemble gauge items with override-by-id semantics ---
% Rule:
%   1) start with file gauges (if any)
%   2) apply JSON items on top:
%        - if same id exists, override x/y/label/label_offset if provided
%        - if id is new, append

%items = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
items = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{},'show',{});
id_index = containers.Map('KeyType','char','ValueType','double');

% canonicalize id into a map key
idkey = @(v) gauge_id_key(v);

% 1) file gauges first
if use_file
    % Accept either:
    %   gauges.setgauges_file (new; clearer)
    %   gauges.file          (old)
    f = getfield_default(gcfg,'setgauges_file', []);
    if isempty(f)
        f = getfield_default(gcfg,'file','auto');
    end

    [F, ok] = read_setgauges_auto(f);
    if ok && ~isempty(F)
        for i = 1:numel(F)
            it = struct();
            it.id = F(i).id;
            it.x  = F(i).x;
            it.y  = F(i).y;
            it.label = char(string(F(i).id));   % default label = id
            it.label_offset = [];     
            it.show = true;          % defer to default/by_id later

            items(end+1) = it; 
            id_index(idkey(it.id)) = numel(items);
        end
    end
end

% 2) JSON items override / append
if use_json && isfield(gcfg,'items') && ~isempty(gcfg.items)
    J = normalize_json_gauges(gcfg.items);

    for j = 1:numel(J)
        key = idkey(J(j).id);
        %if isequal(J(j).id,14), keyboard; end
        if isKey(id_index, key)
            % override existing entry
            k = id_index(key);

            if isfield(J(j),'x') && ~isempty(J(j).x), items(k).x = J(j).x; end
            if isfield(J(j),'y') && ~isempty(J(j).y), items(k).y = J(j).y; end

            if isfield(J(j),'label') && ~isempty(J(j).label)
                items(k).label = char(string(J(j).label));
            end

            if isfield(J(j),'label_offset') && ~isempty(J(j).label_offset)
                items(k).label_offset = J(j).label_offset;
            end

            %if isfield(J(j),'show')
            %    items(k).show = logical(J(j).show);
            %end

            if isfield(J(j),'show') && ~isempty(J(j).show)
                items(k).show = logical(J(j).show);
            end

        else
            % append new item
            items(end+1) = J(j); 
            id_index(key) = numel(items);
            if ~isfield(J(j),'show')
                J(j).show = true;
            end
        end
    end
end

if isempty(items)
    G.show = false;
    return
end

% --- convert to columns + offsets ---
n = numel(items);
G.id    = cell(n,1);
G.label = cell(n,1);
G.x     = zeros(n,1);
G.y     = zeros(n,1);
G.dx    = zeros(n,1);
G.dy    = zeros(n,1);
G.show_item = true(n,1);

for i = 1:n
    %G.id{i} = gauge_id_key(items(i).id);
    G.id{i} = items(i).id;
    G.x(i) = items(i).x;
    G.y(i) = items(i).y;

    if isfield(items(i),'show')
        G.show_item(i) = logical(items(i).show);
    else
        G.show_item(i) = true;
    end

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

function off = lookup_offset(m, id)
% Look up per-id label offset from either containers.Map or struct.
% Uses canonical id key logic so "1" and 1 map the same.
off = [];
if isempty(m), return; end

key = gauge_id_key(id);

try
    if isa(m,'containers.Map')
        if isKey(m, key), off = m(key); end
    elseif isstruct(m)
        if isfield(m, key), off = m.(key); end
    end
catch
    off = [];
end
end

function k = gauge_id_key(id)
%GAUGE_ID_KEY Canonical key for gauge IDs (numeric or string).
% - numeric -> integer string if it's close to integer, else full string
% - string  -> trimmed
if isnumeric(id)
    if isscalar(id) && isfinite(id) && abs(id - round(id)) < 1e-9
        k = sprintf('%d', round(id));
    else
        k = char(string(id));
    end
else
    k = strtrim(char(string(id)));
end
end
