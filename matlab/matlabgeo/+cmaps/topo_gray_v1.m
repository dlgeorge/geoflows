function C = topo_gray_v1(zbreaks)
%CMAPS.TOPO_GRAY_V1 Grayscale topo colormap as Nx4 [z R G B].

if nargin < 1 || isempty(zbreaks)
    zbreaks = [0, 500, 1000, 1500, 2000, 2500, 3000];
end

zbreaks = zbreaks(:);
n = numel(zbreaks);

g = linspace(0.20, 0.92, n)';      % dark->light gray
C = [zbreaks, g, g, g];
end
