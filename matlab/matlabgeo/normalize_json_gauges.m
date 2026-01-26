function J = normalize_json_gauges(items)
%NORMALIZE_JSON_GAUGES Normalize cfg.gauges.items into a struct array.
%
% Accepts:
%   - cell array of structs
%   - struct array
%
% Produces struct array with fields:
%   id, x, y, label (optional), label_offset (optional)

J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});

try
    if isempty(items)
        return
    end

    % allow struct array
    if isstruct(items) && ~isscalar(items)
        items = num2cell(items);
    end

    % allow scalar struct
    if isstruct(items) && isscalar(items)
        items = {items};
    end

    if ~iscell(items)
        return
    end

    for i = 1:numel(items)
        it = items{i};
        if ~isstruct(it), continue; end
        if ~isfield(it,'id') || ~isfield(it,'x') || ~isfield(it,'y'), continue; end

        s = struct();
        s.id = it.id;
        s.x  = it.x;
        s.y  = it.y;

        if isfield(it,'label') && ~isempty(it.label)
            s.label = it.label;
        else
            s.label = [];
        end

        if isfield(it,'label_offset') && ~isempty(it.label_offset)
            s.label_offset = it.label_offset;
        else
            s.label_offset = [];
        end

        if isempty(s.label_offset)
            if isfield(it,'label_dx') && isfield(it,'label_dy')
                s.label_offset = [it.label_dx, it.label_dy];
            end
        end

        J(end+1) = s; %#ok<AGROW>
    end
catch
    J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
end
end


