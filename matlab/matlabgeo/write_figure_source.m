function write_figure_source(runDir)
%WRITE_FIGURE_SOURCE Create runDir/figure_source.txt with provenance.

fname = fullfile(runDir,'figure_source.txt');
% Overwrite is allowed (caller decides when to refresh)

% Data source being plotted
if evalin('base',"exist('outputdir','var')")
    data_outputdir = evalin('base','outputdir');
else
    data_outputdir = pwd;
end

% Plot script locations
setplot_path  = which('setplot2');
afterframe_path = which('afterframe');
beforeframe_path = which('beforeframe');
setfig_path   = which('setfigproperties');

% Git commit for the repo containing setplot2 (best proxy for plotting code version)
plot_commit = '(unknown)';
plot_repo_dir = '(unknown)';
if ~isempty(setplot_path)
    plot_repo_dir = fileparts(setplot_path);
    cmd = sprintf('cd "%s" && git rev-parse --short HEAD', plot_repo_dir);
    [st,hash] = system(cmd);
    if st == 0
        plot_commit = strtrim(hash);
    end
end

% Figure size (current window)
set(gcf,'Units','pixels');
pos = get(gcf,'Position');  % [x y w h]
figW = pos(3); figH = pos(4);

% Snapshot a couple common plot vars
PlotType = '(unknown)'; mq = '(unknown)';
if evalin('base',"exist('PlotType','var')"), PlotType = num2str(evalin('base','PlotType')); end
if evalin('base',"exist('mq','var')"), mq = num2str(evalin('base','mq')); end

fid = fopen(fname,'w');
fprintf(fid,"figure_source.txt\n");
fprintf(fid,"=================\n\n");
fprintf(fid,"Created: %s\n\n", datestr(now,'yyyy-mm-dd HH:MM:SS'));
fprintf(fid,"Run folder:\n  %s\n\n", runDir);
fprintf(fid,"Working directory at plot time:\n  %s\n\n", pwd);
fprintf(fid,"Data outputdir (Clawpack 'outputdir'):\n  %s\n\n", data_outputdir);

fprintf(fid,"Plot scripts:\n");
fprintf(fid,"  setplot2:        %s\n", setplot_path);
fprintf(fid,"  beforeframe:     %s\n", beforeframe_path);
fprintf(fid,"  afterframe:      %s\n", afterframe_path);
fprintf(fid,"  setfigproperties:%s\n\n", setfig_path);

fprintf(fid,"Plot code version:\n");
fprintf(fid,"  repo dir:  %s\n", plot_repo_dir);
fprintf(fid,"  git commit:%s\n\n", plot_commit);

fprintf(fid,"Plot parameters snapshot:\n");
fprintf(fid,"  PlotType: %s\n", PlotType);
fprintf(fid,"  mq:       %s\n\n", mq);

fprintf(fid,"Figure window size (pixels): %d x %d\n", figW, figH);
fclose(fid);
end
