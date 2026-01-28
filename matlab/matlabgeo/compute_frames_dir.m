function frames_dir = compute_frames_dir(cfg)
%COMPUTE_FRAMES_DIR Build frames output folder name (string).
%
% Default token order:
%   <prefix>__<parent2>__<parent1>__<localcfg_parent>__<date>
%
% Where:
%   parent1 = parent of current _output dir (e.g. T16hrs_...)
%   parent2 = parent of parent1 (e.g. V200k12)
%   localcfg_parent = parent of folder containing afterframe.m (e.g. mapview_domain_p_labels)
%   date = parsed from _output_YYYY-MM-DD... if present; else today's date
%
% Config (cfg.frames_dir):
%   prefix (default "frames")
%   sep (default "__")
%   include_parent (default true)
%   include_parent2 (default true)
%   include_localcfg (default true)
%   include_date (default true)
%
% Optional overrides (if non-empty):
%   override_parent
%   override_parent2
%   override_localcfg
%   override_date
%
% Optional extra tokens appended:
%   custom_parts  (cell array or string array)

if nargin < 1 || ~isstruct(cfg)
    cfg = struct();
end

fcfg = getfield_default(cfg, 'frames_dir', struct());

prefix = getfield_default(fcfg, 'prefix', 'frames');
sep    = getfield_default(fcfg, 'sep', '__');

inc_p1   = logical(getfield_default(fcfg, 'include_parent',   true));
inc_p2   = logical(getfield_default(fcfg, 'include_parent2',  true));
inc_loc  = logical(getfield_default(fcfg, 'include_localcfg', true));
inc_date = logical(getfield_default(fcfg, 'include_date',     true));

% -------------------------------------------------------------------------
% Infer tokens from filesystem
% -------------------------------------------------------------------------
cwd = pwd;  % expected to be .../_output_YYYY-MM-DD...
[sim_parent, outdir_name] = fileparts(cwd);  %#ok<ASGLU>

% parent1/parent2 from path
[parent_of_sim, parent1] = fileparts(sim_parent);  % parent1 = T16hrs...
[~, parent2]             = fileparts(parent_of_sim); % parent2 = V200k12

% localcfg_parent = parent of folder containing afterframe.m
localcfg = 'localcfg_parent_unknown';
af = which('afterframe');
if ~isempty(af)
    localconfig_dir = fileparts(af);          % .../<appname>/localconfig
    app_dir         = fileparts(localconfig_dir);  % .../<appname>
    [~, localcfg]   = fileparts(app_dir);     % <appname>
end

% date token
date_tok = datestr(now,'yyyy-mm-dd');
m = regexp(outdir_name, '_output_(\d{4}-\d{2}-\d{2})', 'tokens', 'once');
if ~isempty(m)
    date_tok = m{1};
end

% -------------------------------------------------------------------------
% Optional overrides from cfg
% -------------------------------------------------------------------------
parent1  = getfield_default(fcfg, 'override_parent',   parent1);
parent2  = getfield_default(fcfg, 'override_parent2',  parent2);
localcfg = getfield_default(fcfg, 'override_localcfg', localcfg);
date_tok = getfield_default(fcfg, 'override_date',     date_tok);

% -------------------------------------------------------------------------
% Assemble
% -------------------------------------------------------------------------
parts = {prefix};

if inc_p2,   parts{end+1} = parent2;  end %#ok<AGROW>
if inc_p1,   parts{end+1} = parent1;  end %#ok<AGROW>
if inc_loc,  parts{end+1} = localcfg; end %#ok<AGROW>
if inc_date, parts{end+1} = date_tok; end %#ok<AGROW>

extra = getfield_default(fcfg, 'custom_parts', []);
if ~isempty(extra)
    extra = cellstr(extra);           % accepts string array or cell
    extra = extra(:)';                % row
    parts = [parts, extra];           %#ok<AGROW>
end

% sanitize each token a bit (avoid spaces/slashes)
for i = 1:numel(parts)
    parts{i} = sanitize_token(parts{i});
end

frames_dir = strjoin(parts, sep);

end

% -------------------------------------------------------------------------
% helpers (keep local to avoid dependency chain)
% -------------------------------------------------------------------------
function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end

function t = sanitize_token(x)
t = char(string(x));
t = strtrim(t);
% replace whitespace with underscores
t = regexprep(t,'\s+','_');
% kill path separators and other awkward chars
t = regexprep(t,'[\\/]+','_');
t = regexprep(t,'[^A-Za-z0-9._-]','_');
% compress runs of underscores
t = regexprep(t,'_+','_');
end
