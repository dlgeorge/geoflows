function makeframefigure_runfolder()
%MAKEFRAMEFIGURE_RUNFOLDER Save figure outputs into ./<frames_dir>/ inside _output.
% Controlled by plotcfg.figure.save:
%   enabled: true/false
%   formats: ["png"] | ["pdf"] | ["png","pdf"]
%   pdf_renderer: "painters" | "opengl"  (used by makeframepdf)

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

% ---------------- Read save config from plotcfg (base) ----------------
plotcfg = struct();
try, plotcfg = evalin('base','plotcfg'); catch, end

figcfg  = getfield_default(plotcfg,'figure',struct());
savecfg = getfield_default(figcfg,'save',struct());

enabled = getfield_default(savecfg,'enabled',true);
try
    enabled = logical(enabled);
catch
    enabled = true;
end
if ~enabled
    return
end

formats = getfield_default(savecfg,'formats',{'png'});
if ischar(formats) || isstring(formats)
    formats = cellstr(string(formats));
end
formats = lower(string(formats(:))).';

pdf_renderer = lower(string(getfield_default(savecfg,'pdf_renderer','painters')));

% ---------------- Ensure folder exists ----------------
if exist(frames_dir,'dir') ~= 7
    mkdir(frames_dir);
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

% ---------------- Save requested formats into frames_dir ----------------
oldpwd = pwd;
try
    cd(frames_dir);

    % These are SCRIPTS, so they need vars in *this* workspace:
    Frame = Frame_local; %#ok<NASGU>

    % Provide renderer for makeframepdf (script reads it if present)
    pdf_renderer_local = char(pdf_renderer); %#ok<NASGU>
    pdf_content_type_local = char(lower(string(getfield_default(savecfg,'pdf_content_type','vector'))));
 
    for f = formats
        switch char(f)
            case 'png'
                makeframepng;   % script expects Frame
            case 'pdf'
                makeframepdf;   % script expects Frame (and optionally pdf_renderer_local)
            otherwise
                warning('makeframefigure_runfolder: unsupported format "%s" (skipping).', char(f));
        end
    end

catch ME
    cd(oldpwd);
    rethrow(ME);
end
cd(oldpwd);

end

% -------------------------------------------------------------------------
function v = getfield_default(s, name, dflt)
if isstruct(s) && isfield(s,name) && ~isempty(s.(name))
    v = s.(name);
else
    v = dflt;
end
end
