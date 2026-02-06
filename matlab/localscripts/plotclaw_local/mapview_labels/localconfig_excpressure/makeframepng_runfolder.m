function makeframepng_runfolder()
%MAKEFRAMEPNG_RUNFOLDER Save PNGs into ./<frames_dir>/ inside the _output directory
% and write/refresh figure provenance.

% ---------------- Determine frames output folder name ----------------
frames_dir = '';
try
    if evalin('base','exist(''frames_dir'',''var'')')
        frames_dir = evalin('base','frames_dir');
    end
catch
    frames_dir = '';
end

if isempty(frames_dir)
    % fallback (older scheme)
    cwd = pwd;
    [parentdir, outdirname] = fileparts(cwd);
    [~, parentname] = fileparts(parentdir);
    outname = regexprep(outdirname,'^_','');   % drop leading underscore
    frames_dir = sprintf('%s__%s', parentname, outname);
    frames_dir = regexprep(frames_dir,'[^A-Za-z0-9._-]','_');
end

% ---------------- Ensure folder exists ----------------
if exist(frames_dir,'dir') ~= 7
    mkdir(frames_dir);
end

% ---------------- Get Frame from caller (afterframe script) ----------------
try
    Frame_local = evalin('caller','Frame');
catch
    error('makeframepng_runfolder:FrameMissing', ...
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

% ---------------- Save PNG into frames_dir ----------------
oldpwd = pwd;
try
    cd(frames_dir);

    % CRITICAL: makeframepng is a SCRIPT, so it needs Frame in *this* workspace.
    Frame = Frame_local; %#ok<NASGU>

    makeframepng;   % script that expects variable Frame

catch ME
    cd(oldpwd);
    rethrow(ME);
end
cd(oldpwd);

end
