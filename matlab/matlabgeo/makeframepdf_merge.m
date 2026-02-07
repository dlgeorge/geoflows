% MAKEFRAMEPDF_MERGE merges frame?????_bg.pdf + frame?????_txt.pdf into frame?????.pdf using qpdf.
% Expects variable Frame in workspace.

framest = num2str(Frame);
while(size(framest,2))<5
    framest = ['0',framest];
end
fname = ['frame' framest];

bg  = [fname '_bg.pdf'];
txt = [fname '_txt.pdf'];
out = [fname '.pdf'];

if exist(bg,'file') ~= 2
    error('makeframepdf_merge: missing %s', bg);
end
if exist(txt,'file') ~= 2
    error('makeframepdf_merge: missing %s', txt);
end

% Ensure qpdf exists
[st,~] = system('command -v qpdf >/dev/null 2>&1');
if st ~= 0
    error('makeframepdf_merge: qpdf not found. Install with: sudo apt install qpdf');
end

% IMPORTANT: run qpdf with a clean loader environment so MATLAB/conda libs
% don't override system libstdc++ / libqpdf.
cmd = sprintf('env -u LD_LIBRARY_PATH -u LD_PRELOAD qpdf --overlay "%s" -- "%s" "%s"', ...
              txt, bg, out);

[status, msg] = system(cmd);
if status ~= 0
    error('makeframepdf_merge failed: %s', msg);
end
