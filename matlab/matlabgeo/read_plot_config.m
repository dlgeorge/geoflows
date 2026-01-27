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

% Resolve mfiles directory
if ~isempty(opt.path)
    mfiles_dir = char(opt.path);
else
    af = which(char(opt.anchor));
    if isempty(af)
        if opt.strict
            error('read_plot_config: cannot locate anchor "%s" on path', opt.anchor);
        else
            cfg = struct();
            return
        end
    end
    mfiles_dir = fileparts(af);
end

cfgfile = fullfile(mfiles_dir,'plot_config.json');
if ~exist(cfgfile,'file')
    if opt.strict
        error('read_plot_config: missing %s', cfgfile);
    else
        cfg = struct();
        return
    end
end

cfg = jsondecode(fileread(cfgfile));
end
