function runID = get_runID_from_pwd()
%GET_RUNID_FROM_PWD Build a readable runID from pwd parent + output dir basename.

cwd = pwd;
[parentdir, outputdir] = fileparts(cwd);
[~, parentname] = fileparts(parentdir);

outputname = regexprep(outputdir,'^_','');  % drop leading underscore
runID = sprintf('%s__%s', parentname, outputname);

% sanitize: keep it filesystem-friendly
runID = regexprep(runID,'[^A-Za-z0-9._-]','_');
end
