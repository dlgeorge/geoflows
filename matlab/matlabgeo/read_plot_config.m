function cfg = read_plot_config(varargin)
%READ_PLOT_CONFIG Read plot_config.json near local application mfiles (localconfig).
%
% Usage:
%   cfg = read_plot_config()                      % uses afterframe.m location
%   cfg = read_plot_config('anchor','afterframe') % or 'setplot2', etc.
%   cfg = read_plot_config('path','/.../localconfig')   % explicit folder
%   cfg = read_plot_config('strict',true)         % error if missing

p = inputParser;
addParameter(p,'anchor','afterframe',@(s)ischar(s)||isstring(s));
addParameter(p,'path','',@(s)ischar(s)||isstring(s));
addParameter(p,'strict',false,@(b)islogical(b)||ismember(b,[0 1]));
parse(p,varargin{:});
opt = p.Results;

% ---------------- resolve mfiles_dir ----------------
if ~isempty(opt.path)
    mfiles_dir = char(opt.path);
else
    anchor = char(opt.anchor);

    af_all = which(anchor,'-all');
    if isempty(af_all)
        if opt.strict
            error('read_plot_config: cannot locate anchor "%s" on path', anchor);
        else
            cfg = struct();
            return
        end
    end

    % Normalize to cell array
    if ischar(af_all)
        af_all = {af_all};
    end

    % Prefer an anchor that lives next to plot_config.json
    mfiles_dir = '';
    for k = 1:numel(af_all)
        cand_dir = fileparts(af_all{k});
        cand_cfg = fullfile(cand_dir,'plot_config.json');
        if exist(cand_cfg,'file')
            mfiles_dir = cand_dir;
            break
        end
    end

    % If not found, fall back to the first match (old behavior)
    if isempty(mfiles_dir)
        mfiles_dir = fileparts(af_all{1});
    end
end

cfgfile = fullfile(mfiles_dir,'plot_config.json');

% ---------------- read ----------------
if ~exist(cfgfile,'file')
    if opt.strict
        % Helpful message for debugging:
        af_all = which(char(opt.anchor),'-all');
        if ischar(af_all), af_all = {af_all}; end
        msg = sprintf('read_plot_config: missing %s\nAnchor candidates were:\n', cfgfile);
        for k = 1:numel(af_all)
            msg = sprintf('%s  %s\n', msg, af_all{k});
        end
        error('%s', msg);
    else
        warning('read_plot_config: no plot_config.json at %s (returning empty cfg)', cfgfile);
        cfg = struct();
        return
    end
end

try
    cfg = jsondecode(fileread(cfgfile));
catch ME
    if opt.strict
        error('read_plot_config: failed to parse %s:\n%s', cfgfile, ME.message);
    else
        warning('read_plot_config: failed to parse %s (returning empty cfg):\n%s', cfgfile, ME.message);
        cfg = struct();
        return
    end
end

end

