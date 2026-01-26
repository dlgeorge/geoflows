function write_figure_source(runid)
%WRITE_FIGURE_SOURCE Write figure provenance to runid/figure_source.txt
%
% Requirements
%   - Local mfiles path should be the folder containing afterframe.m etc.
%     (i.e., application_repo/.../mfiles.
%   - Plotting folder should be parent of that local mfiles folder, and be
%     repo-relative like the working directory.
%   - Working directory / plotting folder / local mfiles / repo should be
%   - Also print geoflows git commit

if nargin < 1 || isempty(runid)
    error('write_figure_source: runid is required');
end

if ~exist(runid,'dir')
    mkdir(runid);
end

outfile = fullfile(runid, 'figure_source.txt');

% ---- basics ----
tstamp = datestr(now, 'yyyy-mm-dd HH:MM:SS');
host   = local_hostname();
cwd_abs = pwd;

% ---- spatial extent if available ----
has_extent = false;
try
    x1 = evalin('base','x1');
    y1 = evalin('base','y1');
    x2 = evalin('base','x2');
    y2 = evalin('base','y2');
    has_extent = true;
catch
    has_extent = false;
end

% ---- find LOCAL mfiles folder from a local script (afterframe) ----
afterframe_path = which('afterframe');
if isempty(afterframe_path)
    % fallback options if afterframe isn't on path for some reason
    afterframe_path = which('beforeframe');
end
if isempty(afterframe_path)
    afterframe_path = which('setplot2');
end

if isempty(afterframe_path)
    % Can't reliably determine local mfiles folder; fall back to cwd
    local_mfiles_abs = '';
    plotfolder_abs   = '';
else
    local_mfiles_abs = fileparts(afterframe_path);      % .../mfiles
    plotfolder_abs   = fileparts(local_mfiles_abs);     % parent of mfiles
end

% ----app repo context from current working directory ----
[bw_ok, bw_root_abs, bw_commit] = git_root_and_commit(cwd_abs);

if bw_ok
    bw_name   = basename(bw_root_abs);   % e.g. BakerWest
    cwd_rel   = rel_to_repo(bw_root_abs, cwd_abs, bw_name);

    if ~isempty(plotfolder_abs)
        plotfolder_rel = rel_to_repo(bw_root_abs, plotfolder_abs, bw_name);
    else
        plotfolder_rel = '(unavailable)';
    end

    if ~isempty(local_mfiles_abs)
        local_mfiles_rel = rel_to_repo(bw_root_abs, local_mfiles_abs, bw_name);
    else
        local_mfiles_rel = '(unavailable)';
    end

    bw_repo_label = bw_name;             % requested: show just BakerWest
else
    % Not in a git repo: fall back to absolute paths
    cwd_rel         = cwd_abs;
    plotfolder_rel  = plotfolder_abs;
    local_mfiles_rel = local_mfiles_abs;
    bw_repo_label   = '(not a git repo)';
    bw_commit       = '(unavailable)';
end

% ---- geoflows commit only (determine via known geoflows function) ----
% Anchor on a "general library" function that is NOT local:
gf_anchor = which('plotclaw2');
if isempty(gf_anchor)
    gf_anchor = which('plotframe2');
end
if isempty(gf_anchor)
    gf_anchor = which('printpng');  % another common general utility
end

gf_commit = '(unavailable)';
if ~isempty(gf_anchor)
    gf_dir = fileparts(gf_anchor);
    [gf_ok, ~, gf_commit_tmp] = git_root_and_commit(gf_dir);
    if gf_ok && ~isempty(gf_commit_tmp)
        gf_commit = gf_commit_tmp;
    end
end

% ---- run folder ----
runid_pretty = strrep(runid, '__', filesep);
runid_pretty = strrep(runid_pretty, '\', filesep);
runid_pretty = strrep(runid_pretty, '/', filesep);
runid_pretty_posix = strrep(runid_pretty, filesep, '/');

% ---- frame if available ----
frame_str = '';
try
    Frame = evalin('base','Frame');
    frame_str = sprintf('%d', Frame);
catch
end

% =====================================================================
% Write TEXT file
% =====================================================================
fid = fopen(outfile, 'w');
if fid < 0
    warning('write_figure_source: Could not open %s for writing', outfile);
else

    fprintf(fid, 'Figure source (provenance)\n');
    fprintf(fid, 'Generated: %s\n', tstamp);
    fprintf(fid, 'Machine: %s\n', host);

    %if ~isempty(frame_str)
    %    fprintf(fid, 'Frame: %s\n', frame_str);
    %end

    fprintf(fid, 'Run folder: %s\n', runid_pretty_posix);

    if has_extent
        fprintf(fid, 'Spatial extent:\n');
        fprintf(fid, '  Lower-left (xll, yll): (%.0f, %.0f)\n', x1, y1);
        fprintf(fid, '  Upper-right (xur, yur): (%.0f, %.0f)\n', x2, y2);
    end


    % repos and paths
    fprintf(fid, 'Working directory (repo-relative): %s\n', cwd_rel);
    fprintf(fid, 'Plotting folder (repo-relative): %s\n', plotfolder_rel);
    fprintf(fid, 'Local mfiles (repo-relative): %s\n', local_mfiles_rel);

    fprintf(fid, 'Repo: %s\n', bw_repo_label);
    fprintf(fid, 'Git commit: %s\n', bw_commit);

    fprintf(fid, 'Library mfiles: geoflows/matlab\n');
    fprintf(fid, 'Geoflows git commit: %s\n', gf_commit);

    fclose(fid);

end

% ================================================================
% Write figure_source.json (same info as text file)
% ================================================================

jsonfile = fullfile(runid, 'figure_source.json');

meta = struct();
meta.generated = tstamp;
meta.machine   = host;

% Frame number if available
%if ~isempty(frame_str)
%    meta.frame = str2double(frame_str);
%end

meta.run_folder = runid_pretty_posix;

% Spatial extent if available (from x1,y1,x2,y2)
if has_extent
    meta.extent = struct( ...
        'xmin', x1, ...
        'ymin', y1, ...
        'xmax', x2, ...
        'ymax', y2 );
end

meta.working_directory = cwd_rel;
meta.plotting_folder   = plotfolder_rel;
meta.local_mfiles      = local_mfiles_rel;

meta.app_repo       = bw_repo_label;
meta.app_git_commit = bw_commit;

meta.library_mfiles      = 'geoflows/matlab';
meta.geoflows_git_commit = gf_commit;

% Write JSON

% Write JSON (best effort)
try
    % --- Gauges provenance + resolved gauges (from plotcache if available) ---
    try
        plotcfg = evalin('base','plotcfg');
    catch
        plotcfg = struct();
    end
    try
        plotcache = evalin('base','plotcache');
    catch
        plotcache = struct();
    end

    meta.gauges = struct();

    % What did config request?
    if isfield(plotcfg,'gauges') && isstruct(plotcfg.gauges)
        gcfg = plotcfg.gauges;
        meta.gauges.show   = getfield_default(gcfg,'show',true);
        meta.gauges.source = char(string(getfield_default(gcfg,'source','auto')));
        % record explicit file setting if present (your config may call it 'file' or 'setgauges_file')
        if isfield(gcfg,'file'),          meta.gauges.file_setting = gcfg.file; end
        if isfield(gcfg,'setgauges_file'),meta.gauges.file_setting = gcfg.setgauges_file; end
    else
        meta.gauges.show   = false;
        meta.gauges.source = 'none';
    end

    % What did we actually use? (resolved + overrides already applied)
    if isfield(plotcache,'gauges') && isstruct(plotcache.gauges) && isfield(plotcache.gauges,'show')
        G = plotcache.gauges;
        meta.gauges.resolved_show = logical(G.show);

        % include the actual detected file (if your cache stores it; see tweak below)
        if isfield(G,'provenance') && isstruct(G.provenance)
            meta.gauges.provenance = G.provenance;
        end

        if G.show && isfield(G,'x') && ~isempty(G.x)
            n = numel(G.x);
            items = repmat(struct('id',[],'x',[],'y',[],'label','','label_offset',[]), n, 1);
            for i = 1:n
                items(i).id = G.id{i};
                items(i).x  = G.x(i);
                items(i).y  = G.y(i);
                items(i).label = G.label{i};
                items(i).label_offset = [G.dx(i), G.dy(i)];
            end
            meta.gauges.items = items;
        else
            meta.gauges.items = [];
        end
    end

    jtxt = jsonencode(meta);
    fid = fopen(jsonfile, 'w');
    if fid < 0
        warning('write_figure_source: Could not open %s for writing (skipping provenance JSON).', jsonfile);
    else
        fprintf(fid, '%s\n', jtxt);
        fclose(fid);
    end
catch ME
    warning('write_figure_source: Failed writing provenance JSON:\n%s', getReport(ME));
end



% ================================================================
% Determine extent + CRS and write GeoJSON bbox
% Prefer plot_config.json if present
% ================================================================

extent = struct('xmin',[],'ymin',[],'xmax',[],'ymax',[]);
crs = '';

have_cfg = false;
try
    cfg = read_plot_config();
    if isfield(cfg,'extent')
        extent = cfg.extent;
        have_cfg = true;
    end
    if isfield(cfg,'crs')
        crs = cfg.crs;
    end
catch
    % no config; fall back below
end

if ~have_cfg
    % fallback to base workspace (your earlier x1,x2,y1,y2)
    try
        x1 = evalin('base','x1'); y1 = evalin('base','y1');
        x2 = evalin('base','x2'); y2 = evalin('base','y2');
        extent.xmin = x1; extent.ymin = y1;
        extent.xmax = x2; extent.ymax = y2;
    catch
        % no extent available; skip geojson
        extent = [];
    end
end

%if ~isempty(extent) && all(isfield(extent, {'xmin','ymin','xmax','ymax'}))
if isstruct(extent) && all(isfield(extent,{'xmin','ymin','xmax','ymax'})) && ...
   all(cellfun(@(f) ~isempty(extent.(f)) && isfinite(extent.(f)), {'xmin','ymin','xmax','ymax'}))

    try
        %write_extent_geojson(runid, extent, crs);
        % pull gauges cache if available
        G = [];
        try
            plotcache = evalin('base','plotcache');
            if isfield(plotcache,'gauges')
                G = plotcache.gauges;
            end
        catch
        end

        write_plot_geometry_geojson(runid, extent, crs, G);

    catch ME
        % keep provenance text/json even if geojson fails
        warning('GeoJSON write failed:\n%s', getReport(ME));
    end
end



end


% ======================================================================
% helpers
% ======================================================================

function [ok, root_abs, commit] = git_root_and_commit(path_in)
% Find git root + commit for a given path (uses git -C).
ok = false;
root_abs = '';
commit = '';

cmd_root = sprintf('git -C "%s" rev-parse --show-toplevel', path_in);
[st, out] = system(cmd_root);
if st ~= 0
    return
end
root_abs = strtrim(out);

cmd_commit = sprintf('git -C "%s" rev-parse HEAD', path_in);
[st2, out2] = system(cmd_commit);
if st2 == 0
    commit = strtrim(out2);
else
    commit = '';
end

ok = true;
end


function rel = rel_to_repo(repo_root_abs, target_abs, repo_name)
% Return "repo_name/<subpath>" with POSIX slashes. If not inside root, return abs.
rr = char(repo_root_abs);
ta = char(target_abs);

if startsWith(ta, rr)
    sub = ta(numel(rr)+1:end);
    sub = regexprep(sub, '^[\\/]+', '');
    sub = strrep(sub, '\', '/');  % POSIX for readability
    if isempty(sub)
        rel = repo_name;
    else
        rel = [repo_name '/' sub];
    end
else
    rel = ta;
end
end


function s = local_hostname()
[st, out] = system('hostname');
if st == 0
    s = strtrim(out);
else
    s = getenv('HOSTNAME');
    if isempty(s), s = getenv('COMPUTERNAME'); end
    if isempty(s), s = '(unknown)'; end
end
end


function name = basename(p)
p = char(p);
p = regexprep(p, '[\\/]+$', '');
[~, name, ext] = fileparts(p);
name = [name ext];
end
