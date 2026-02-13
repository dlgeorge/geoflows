% setprob.m  (PlotType==15 friendly)
%
% Called by plotclaw2 after setplot2.m.
% For PlotType==15, this script loads plot_config.json and exports:
%   - plotcfg    : configuration struct (with plotcfg.field.*)
%   - plotcache  : per-session cached params/gauges/etc.
%   - frames_dir : computed frames directory name
%
% Robust exports:
%   - global DCLAW_PLOT (preferred bridge between scripts + functions)
%   - base workspace (for interactive/debug)

% ----------------------------------------------------------------------
% Legacy flow_colormap behavior (PlotType ~= 15)
% ----------------------------------------------------------------------
if exist('PlotType','var') && PlotType == 15
    % do NOT define flow_colormap for PlotType=15
else
    % legacy block that defines flow_colormap based on mq
    % (leave your existing legacy code here if you still use PlotType 13/11/12)
end

% ----------------------------------------------------------------------
% Plot cutoffs (defaults; may be overridden by plotcfg.params)
% ----------------------------------------------------------------------
dry_cutoff   = 1e-4;   % keeps thin film visible down to 0.1 mm
alpha_cutoff = 0.05;   % fading threshold

% ======================================================================
% Plot config / overlays (read once per plot session)
% ======================================================================
% Strict config: require plot_config.json near your localconfig/afterframe.m
plotcfg = read_plot_config('strict', true);

% Materialize active field preset (PlotType=15)
% Converts:
%   plotcfg.field.active + plotcfg.field.presets.<name>
% into runtime keys expected by plotting code:
%   plotcfg.field.name / colormap / colorbar / (optional) mq
if isfield(plotcfg,'field') && isstruct(plotcfg.field) && ...
   isfield(plotcfg.field,'presets') && isstruct(plotcfg.field.presets)

    active = '';
    if isfield(plotcfg.field,'active') && ~isempty(plotcfg.field.active)
        active = char(string(plotcfg.field.active));
    end
    if isempty(active)
        error('setprob: plotcfg.field.active is missing/empty');
    end

    presets = plotcfg.field.presets;
    if ~isfield(presets, active)
        error('setprob: active field "%s" not found in plotcfg.field.presets', active);
    end

    fp = presets.(active);

    if ~isfield(fp,'name') || isempty(fp.name)
        error('setprob: field preset "%s" must include "name"', active);
    end
    if ~isfield(fp,'colormap') || ~isstruct(fp.colormap)
        error('setprob: field preset "%s" must include "colormap" object', active);
    end
    if ~isfield(fp,'colorbar') || ~isstruct(fp.colorbar)
        fp.colorbar = struct('show', false);
    end

    plotcfg.field.name     = fp.name;
    plotcfg.field.colormap = fp.colormap;
    plotcfg.field.colorbar = fp.colorbar;

    if isfield(fp,'mq') && ~isempty(fp.mq)
        plotcfg.field.mq = fp.mq;
    end
end

if ~isstruct(plotcfg) || isempty(fieldnames(plotcfg))
    error(['setprob: plotcfg is empty. ' ...
           'read_plot_config returned an empty struct. ' ...
           'Check plot_config.json validity and location.']);
end

if ~isfield(plotcfg,'field') || ~isstruct(plotcfg.field)
    error('setprob: plotcfg.field missing/invalid (PlotType=15 requires field config).');
end

% ----------------------------------------------------------------------
% Params cache (once per plot session)
% ----------------------------------------------------------------------
pcfg = struct();
if isfield(plotcfg,'params') && isstruct(plotcfg.params)
    pcfg = plotcfg.params;
end

plotcache = struct();
plotcache.params = struct();
plotcache.params.rho_f = getfield_default(pcfg,'rho_f',1000.0);
plotcache.params.rho_s = getfield_default(pcfg,'rho_s',2700.0);
plotcache.params.g     = getfield_default(pcfg,'g',9.81);
plotcache.params.eps_h = getfield_default(pcfg,'eps_h',1e-6);
plotcache.params.p_atm = getfield_default(pcfg,'p_atm',0.0);
plotcache.params.eta_0 = getfield_default(pcfg,'eta_0',0.0);

% ----------------------------------------------------------------------
% Frames directory (config-driven)
% ----------------------------------------------------------------------
frames_dir = compute_frames_dir(plotcfg);

% ----------------------------------------------------------------------
% Gauges cache (file + optional JSON overrides-by-id)
% ----------------------------------------------------------------------
plotcache.gauges = build_gauges_cache(plotcfg);

% ----------------------------------------------------------------------
% Dry / alpha cutoffs (visual masking + transparency)
% ----------------------------------------------------------------------
params = struct();
if isfield(plotcfg,'params') && isstruct(plotcfg.params)
    params = plotcfg.params;
end

% eps_h baseline
eps_h = getfield_default(params,'eps_h',1.0e-4);

% dry cutoff
if ~exist('dry_cutoff','var') || isempty(dry_cutoff)
    if isfield(params,'plot_min_depth') && ~isempty(params.plot_min_depth)
        dry_cutoff = params.plot_min_depth;
    else
        dry_cutoff = eps_h;
    end
else
    % allow params override if present
    if isfield(params,'plot_min_depth') && ~isempty(params.plot_min_depth)
        dry_cutoff = params.plot_min_depth;
    end
end

% alpha cutoff
if ~exist('alpha_cutoff','var') || isempty(alpha_cutoff)
    if isfield(params,'alpha_cutoff') && ~isempty(params.alpha_cutoff)
        alpha_cutoff = params.alpha_cutoff;
    else
        alpha_cutoff = eps_h;
    end
else
    if isfield(params,'alpha_cutoff') && ~isempty(params.alpha_cutoff)
        alpha_cutoff = params.alpha_cutoff;
    end
end

% ----------------------------------------------------------------------
% Export to global (robust bridge) and base (debug friendliness)
% ----------------------------------------------------------------------
global DCLAW_PLOT
DCLAW_PLOT = struct();
DCLAW_PLOT.plotcfg     = plotcfg;
DCLAW_PLOT.plotcache   = plotcache;
DCLAW_PLOT.frames_dir  = frames_dir;
DCLAW_PLOT.dry_cutoff  = dry_cutoff;
DCLAW_PLOT.alpha_cutoff= alpha_cutoff;
DCLAW_PLOT.eps_h       = eps_h;

% Also export into current workspace (scripts will see these directly)
% (plotframe2/dclaw_plot2 run in this workspace chain)
% NOTE: these assignments are no-ops if vars already exist with same values.
% They are here for clarity.
% plotcfg, plotcache, frames_dir already exist as locals.

% Base exports (interactive/debug)
try, assignin('base','plotcfg',      plotcfg);      catch, end
try, assignin('base','plotcache',    plotcache);    catch, end
try, assignin('base','frames_dir',   frames_dir);   catch, end
try, assignin('base','dry_cutoff',   dry_cutoff);   catch, end
try, assignin('base','alpha_cutoff', alpha_cutoff); catch, end
try, assignin('base','eps_h',        eps_h);        catch, end

% Also expose for scripts that explicitly evalin('base',...)
% (kept for compatibility with older local afterframe/beforeframe hooks)
assignin('base','DCLAW_PLOT', DCLAW_PLOT);

% ----------------------------------------------------------------------
% Ensure figures are undocked so window sizing works as intended
% ----------------------------------------------------------------------
try
    set(0,'DefaultFigureWindowStyle','normal');
catch
end

% ----------------------------------------------------------------------
% Run folder used by makeframepng_runfolder / write_figure_source
% ----------------------------------------------------------------------
if ~exist('RunID','var') || isempty(RunID)
    cwd = pwd;
    [parentdir, outputdir] = fileparts(cwd);
    [~, parentname] = fileparts(parentdir);
    outputname = regexprep(outputdir,'^_','');  % strip leading underscore
    RunID = sprintf('%s__%s', parentname, outputname);
    RunID = regexprep(RunID,'[^A-Za-z0-9._-]','_');  % sanitize
end

if ~exist(RunID,'dir')
    mkdir(RunID);
end

% ----------------------------------------------------------------------
% Debug (safe) - show active preset
% ----------------------------------------------------------------------
if isfield(plotcfg,'field') && isstruct(plotcfg.field) && ...
   isfield(plotcfg.field,'active') && ~isempty(plotcfg.field.active)
    disp(['  field.active: ', char(string(plotcfg.field.active))]);
end

% ======================================================================
% helper (local)
% ======================================================================
function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
