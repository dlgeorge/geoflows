function J = normalize_json_gauges(items)
%NORMALIZE_JSON_GAUGES Normalize cfg.gauges.items into a struct array.
%
% Accepts:
%   - cell array of structs
%   - struct array
%   - scalar struct
%
% Requires:
%   - id
%
% Optional:
%   - x, y              (only needed for new gauges)
%   - label
%   - label_offset      [dx dy]
%   - label_dx, label_dy (legacy alternative)
%
% Produces struct array with fields:
%   id, x, y, label, label_offset
%
% Semantics:
%   - If x/y are missing, entry is treated as an OVERRIDE for an existing gauge id
%   - build_gauges_cache decides how to merge

%J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{},'show',{});


try
    if isempty(items)
        return
    end

    % normalize input → cell array
    if isstruct(items) && ~isscalar(items)
        items = num2cell(items);
    elseif isstruct(items)
        items = {items};
    end

    if ~iscell(items)
        return
    end

    for i = 1:numel(items)
        it = items{i};
        if ~isstruct(it), continue; end
        if ~isfield(it,'id'), continue; end

        %s = struct();
        s = struct('id',[],'x',[],'y',[],'label',[],'label_offset',[],'show',[]);
        s.id = it.id;

        % show optional (default: [])
        if isfield(it,'show') && ~isempty(it.show)
            s.show = logical(it.show);
        else
            s.show = [];
        end

        % x/y optional (override-only allowed)
        if isfield(it,'x') && ~isempty(it.x)
            s.x = it.x;
        else
            s.x = [];
        end

        if isfield(it,'y') && ~isempty(it.y)
            s.y = it.y;
        else
            s.y = [];
        end

        % label optional
        if isfield(it,'label') && ~isempty(it.label)
            s.label = it.label;
        else
            s.label = [];
        end

        % label_offset preferred
        if isfield(it,'label_offset') && ~isempty(it.label_offset)
            s.label_offset = it.label_offset;
        else
            s.label_offset = [];
        end

        % legacy dx/dy fallback
        if isempty(s.label_offset)
            if isfield(it,'label_dx') && isfield(it,'label_dy') ...
                    && ~isempty(it.label_dx) && ~isempty(it.label_dy)
                s.label_offset = [it.label_dx, it.label_dy];
            end
        end

        J(end+1) = s; %#ok<AGROW>
    end

catch
    %J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{});
    J = struct('id',{},'x',{},'y',{},'label',{},'label_offset',{},'show',{});

end
end
