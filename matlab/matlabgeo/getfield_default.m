function v = getfield_default(s, name, dflt)
%GETFIELD_DEFAULT Safely get a struct field with a default fallback.
%
% Usage:
%   v = getfield_default(s, 'fieldname', default_value)
%
% Behavior:
%   - If s is not a struct → returns default
%   - If field does not exist → returns default
%   - If field exists but is empty → returns default
%   - Otherwise → returns s.(name)
%
% This is intentionally simple and side-effect free.

if nargin < 3
    error('getfield_default requires 3 arguments');
end

if isstruct(s) && isfield(s, name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
