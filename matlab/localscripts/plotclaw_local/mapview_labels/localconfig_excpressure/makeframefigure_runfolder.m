function makeframefigure_runfolder()
%MAKEFRAMEFIGURE_RUNFOLDER Save figures into subfolders:
%   <frames_dir>/png/
%   <frames_dir>/pdf/
% and write/refresh provenance in <frames_dir>/.

% ---------------- Capture entry directory (should be _output) ----------------
rootpwd = pwd;   % IMPORTANT: anchor all paths to this
oldpwd  = rootpwd;

% ---------------- Determine frames output folder name ----------------
frames_name = '';
try
    if evalin('base','exist(''frames_dir'',''var'')')
        frames_name = evalin('base','frames_dir');  % name only
    end
catch
    frames_name = '';
end

if isempty(frames_name)
    % fallback (older scheme)
    cwd = rootpwd;
    [parentdir, outdirname] = fileparts(cwd);
    [~, parentname] = fileparts(parentdir);
    outname = regexprep(outdirname,'^_','');   % drop leading underscore
    frames_name = sprintf('%s__%s', parentname, outname);
    frames_name = regexprep(frames_name,'[^A-Za-z0-9._-]','_');
end

% Absolute directories (no relative path surprises)
frames_dir = fullfile(rootpwd, frames_name);
png_dir    = fullfile(frames_dir, 'png');
pdf_dir    = fullfile(frames_dir, 'pdf');

% ---------------- Read save config ----------------
save_enabled = true;
formats = string.empty;

try
    plotcfg = evalin('base','plotcfg');
    if isfield(plotcfg,'figure') && isstruct(plotcfg.figure) && ...
       isfield(plotcfg.figure,'save') && isstruct(plotcfg.figure.save)

        sc = plotcfg.figure.save;

        if isfield(sc,'enabled') && ~isempty(sc.enabled)
            save_enabled = logical(sc.enabled);
        end

        if isfield(sc,'formats') && ~isempty(sc.formats)
            formats = lower(string(sc.formats));
        end
    end
catch
end

if ~save_enabled
    return
end

do_png = any(formats == "png");
do_pdf = any(formats == "pdf");

% ---------------- Ensure folders exist ----------------
if exist(frames_dir,'dir') ~= 7
    mkdir(frames_dir);
end
if do_png && exist(png_dir,'dir') ~= 7
    mkdir(png_dir);
end
if do_pdf && exist(pdf_dir,'dir') ~= 7
    mkdir(pdf_dir);
end

% ---------------- Get Frame from caller (afterframe script) ----------------
try
    Frame_local = evalin('caller','Frame');
catch
    error('makeframefigure_runfolder:FrameMissing', ...
        'Variable "Frame" not found in caller workspace. Expected afterframe script to define it.');
end

% ---------------- Decide whether to write/refresh provenance ----------------
srcfile = fullfile(frames_dir,'figure_source.txt');
do_refresh = ~exist(srcfile,'file') || (Frame_local == 0);

if do_refresh
    try
        write_figure_source(frames_dir);
    catch
        % keep plotting even if provenance fails
    end
end

% ---------------- Save outputs ----------------
try
    if do_png
        cd(png_dir);
        Frame = Frame_local; %#ok<NASGU>
        makeframepng;        % script -> writes frame#####.png in png_dir
        cd(rootpwd);
    end

    if do_pdf
        cd(pdf_dir);
        Frame = Frame_local; %#ok<NASGU>
        makeframepdf;        % script -> writes PDFs in pdf_dir
        cd(rootpwd);
    end

catch ME
    cd(oldpwd);
    rethrow(ME);
end

cd(oldpwd);
end
