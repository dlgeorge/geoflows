function [dry_ind, alpha_ind] = dclaw_set_dry_ind(h2, dry_cutoff, alpha_cutoff)
%DCLAW_SET_DRY_IND Dry mask + alpha ramp for plotting.
% dry_ind is NaN where h2 < dry_cutoff, else 1.
% alpha_ind ramps from 0..1 for h2 < alpha_cutoff.

if nargin < 2 || isempty(dry_cutoff),  dry_cutoff  = 1e-4; end
if nargin < 3 || isempty(alpha_cutoff), alpha_cutoff = 0.05; end

dry_ind = ones(size(h2));
dry_ind(h2 < dry_cutoff) = NaN;

alpha_ind = ones(size(h2));
m = (h2 < alpha_cutoff);
alpha_ind(m) = (h2(m) ./ alpha_cutoff).^2;
end
