% MAKEFRAMEPDF produces a .pdf file of the current frame.
% Mirrors MAKEFRAMEPNG naming: frame00000.pdf, frame00001.pdf, etc.
%
% Expects variable Frame in workspace.

framest = num2str(Frame);
while(size(framest,2))<5
    framest = ['0',framest];
end
fname = ['frame' framest];      % no extension
outfile = [fname '.pdf'];

fig = gcf;

% --- Make PDF page match figure aspect/size (WYSIWYG) ---
oldUnits = get(fig,'Units');
set(fig,'Units','pixels');
pos_px = get(fig,'Position');   % [x y w h] px
wpx = pos_px(3); hpx = pos_px(4);

% Use screen DPI to convert px -> inches for PaperSize
dpi = get(0,'ScreenPixelsPerInch');
win = wpx / dpi;
hin = hpx / dpi;

set(fig,'PaperUnits','inches');
set(fig,'PaperPositionMode','manual');
set(fig,'PaperPosition',[0 0 win hin]);
set(fig,'PaperSize',[win hin]);   % page == figure

% Export: use opengl so complex surfaces rasterize cleanly
print(fig, fname, '-dpdf', '-opengl');  % writes fname.pdf

% restore
set(fig,'Units',oldUnits);
