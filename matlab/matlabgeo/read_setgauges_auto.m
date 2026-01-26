function [G, ok, fname_used] = read_setgauges_auto(file_setting)
%READ_SETGAUGES_AUTO Read gauge locations from a setgauges*.data file (safe).
%
% Usage:
%   [G, ok, fname_used] = read_setgauges_auto('auto')
%   [G, ok, fname_used] = read_setgauges_auto('setgauges_17.data')
%
% Inputs
%   file_setting : char/string
%       - 'auto' (default): pick newest setgauges*.data in current directory
%       - otherwise: explicit filename (relative or absolute)
%
% Outputs
%   G : struct array with fields .id .x .y  (may be empty)
%   ok : logical (true if file was found/read/parsed without hard failure)
%   fname_used : char (resolved filename used; '' if none)
%
% Notes
%   - This reader ignores comment lines starting with '#'.
%   - Expected first non-comment line is either:
%       * "17 =: ngauges"  (ngauges first token)
%       * "17"            (just the number)
%   - Then expects ngauges data lines with at least:
%       id  x  y  t1  t2  (only id,x,y used; remaining ignored)
%   - If ngauges is 0, returns ok=true and empty G.
%   - This function is intentionally "dumb": no plotting, no offsets, no cfg.
%
% Put this file in a shared location (e.g., geoflows/matlab) so it is not
% duplicated across application scripts.

% defaults
ok = false;
fname_used = '';

G = struct('id',{},'x',{},'y',{});

if nargin < 1 || isempty(file_setting)
    file_setting = 'auto';
end

if isstring(file_setting) || ischar(file_setting)
    file_setting = char(file_setting);
else
    warning('read_setgauges_auto: file_setting must be char/string.');
    return
end

% --- choose filename ---
if strcmpi(strtrim(file_setting),'auto')
    d = dir('setgauges*.data');
    if isempty(d)
        ok = true;   % not an error; just none found
        return
    end
    [~, ix] = max([d.datenum]);   % newest by mod time
    fname_used = d(ix).name;
else
    fname_used = strtrim(file_setting);
end

if isempty(fname_used) || ~exist(fname_used,'file')
    ok = false;
    return
end

% --- read and filter lines (skip comments/blank) ---
fid = fopen(fname_used,'r');
if fid < 0
    ok = false;
    return
end

lines = {};
try
    while true
        tline = fgetl(fid);
        if ~ischar(tline), break; end
        tline = strtrim(tline);
        if isempty(tline), continue; end
        if startsWith(tline,'#'), continue; end
        lines{end+1,1} = tline; %#ok<AGROW>
    end
catch
    % fall through; handled below
end

fclose(fid);

if isempty(lines)
    ok = true;   % file existed but had no data lines
    return
end

% --- parse ngauges from first data line ---
% Examples:
%   "17   =: ngauges"
%   "17"
ng = sscanf(lines{1}, '%d', 1);
if isempty(ng) || ~isfinite(ng) || ng < 0
    ok = false;
    return
end

if ng == 0
    ok = true;
    return
end

% --- parse gauge rows ---
% Each row expected: id x y t1 t2 (we use first 3)
nlines = numel(lines) - 1;
nread  = min(ng, nlines);

if nread <= 0
    ok = true;   % header said >0 but no rows available; treat as ok-ish
    return
end

G(nread) = struct('id',[],'x',[],'y',[]);  %#ok<AGROW>

for i = 1:nread
    vals = sscanf(lines{1+i}, '%f');
    if numel(vals) >= 3
        G(i).id = vals(1);
        G(i).x  = vals(2);
        G(i).y  = vals(3);
    else
        % malformed line: skip by leaving NaNs (or remove later)
        G(i).id = NaN;
        G(i).x  = NaN;
        G(i).y  = NaN;
    end
end

% drop malformed lines if any
good = isfinite([G.id]) & isfinite([G.x]) & isfinite([G.y]);
G = G(good);

ok = true;

end
