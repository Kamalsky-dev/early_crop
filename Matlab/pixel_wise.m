%% resamples data and saves the new one

% ---- user settings ----------------------------------------------------
inFile  = "E:\early_crop\common_res\sentinel2_2023-05-23.tif";     % source GeoTIFF (10 m/pixel)
outFile = "E:\early_crop\common_res\sentinel2_2023-05-23_1p25m.tif";   % destination GeoTIFF
newRes  = 1.25;                 % desired pixel size in metres
epsg    = 32635;                % WGS-84 / UTM zone 35 N
% ----------------------------------------------------------------------

% 1. Read raster & spatial reference -------------------------------
[A,R] = readgeoraster(inFile);          % R is a MapCellsReference object
% (If you need the EPSG automatically, see the note below.)

% 2. Compute scale factor and up-sample with cubic convolution -----
scale = R.CellExtentInWorldX / newRes;  % 10/1.25 = 8
[B,RB] = mapresize(A,R,scale,"cubic");  % preserves map limits

% 3. Write GeoTIFF, including the projection -----------------------
geotiffwrite(outFile,B,RB,CoordRefSysCode=epsg);

%% designed for sentinel-1 also visualizes

% Resample Sentinel-1 SAR (keep VV & VH only) and visualise
% ------------ user settings -------------------------------------------
inFile  = "E:\early_crop\common_res\S1_SAR_2023-05-23_filtered.tif";   % 3-band source (10 m)
outFile = "E:\early_crop\common_res\S1_SAR_2023-05-23_1p25m.tif";     % 2-band destination
newRes  = 1.25;                      % desired pixel size (metres)
epsg    = 32635;                     % WGS-84 / UTM zone 35 N
stretchPcts = [2 98];                % percentile limits for display
% ----------------------------------------------------------------------

% 1. Read raster & drop the 3rd band
[A,R] = readgeoraster(inFile,"OutputType","double");   % A: M×N×3
A      = A(:,:,1:2);                                   % keep VV & VH only

% 2. Compute scale factor and resample with cubic convolution
scale  = R.CellExtentInWorldX / newRes;                % e.g. 10/1.25 = 8
[B,RB] = mapresize(A,R,scale,"cubic");                 % preserves map limits

% 3. Write 2-band GeoTIFF with projection
% (Older MATLAB releases need quoted name–value pairs:)
geotiffwrite(outFile,B,RB,'CoordRefSysCode',epsg);

% 4. Visualise BEFORE resampling
figure('Name','Original resolution','NumberTitle','off');
subplot(1,2,1); stretchShow(A(:,:,1),"VV (10 m)",stretchPcts);
subplot(1,2,2); stretchShow(A(:,:,2),"VH (10 m)",stretchPcts);

% 5. Visualise AFTER resampling
figure('Name','Resampled to 1.25 m','NumberTitle','off');
subplot(1,2,1); stretchShow(B(:,:,1),"VV (1.25 m)",stretchPcts);
subplot(1,2,2); stretchShow(B(:,:,2),"VH (1.25 m)",stretchPcts);

% ---------------------------------------------------------------------
% Helper function (must appear after the script code) ------------------
function stretchShow(img,pltTitle,stretchPcts)
    % Linear stretch between chosen percentiles and display
    img  = double(img);
    lims = prctile(img(~isnan(img)),stretchPcts);      % robust limits
    imshow(img,lims,'InitialMagnification','fit');
    title(pltTitle,'FontWeight','bold');
    axis on; axis image; colorbar;
end

%% 
% read & pre-process -----------------------------------------------------
% --- 1) read & mask, WITHOUT deleting pixels ---
[I,Rsrc] = readgeoraster('common_res/TDX1_SAR_20230510_dB.tif');
%I = I(:,:,1);
nod = -9999;
mask = (I == nod);

% --- 2) build equal-counts quantiser on the VALID pixels only ---
L     = 32;
edges = prctile(I(~mask),linspace(0,100,L+1));

edges = unique(edges,'stable');          % guarantee strict increase
Iq    = zeros(size(I),'uint8');
Iq(~mask) = discretize(I(~mask),edges);  % 1 … (#edges-1)
Iq(mask)  = 0;                                     % flag NoData

% --- 3) set up your 9×9 window & offsets ---
w = 9;
f = floor(w/2);      % = 4
d = 4;
offsets = [  0 d; -d d; -d 0; -d -d ];
if isempty(gcp('nocreate'))          % open one only if none exists
    parpool("threads");              % or parpool('local') / a cluster profile
end
% --- 4) run blockproc in true “sliding-window” mode ---
fun = @(blk) glcmStats(blk.data, L, offsets);
Tex  = blockproc( ...
        Iq,[1 1],fun, ...
        'BorderSize',[f f], ...
        'PadPartialBlocks',true, ...
        'TrimBorder',false, ...
        'UseParallel',true ...      % <-- the only required addition
      ); 

% now Tex is H×W×6 just like SNAP does

% --- 5) write full-resolution GeoTIFF ---
geotiffwrite( ...
   'S1_GLCM_textures_fullsize_TX.tif', ...
    Tex, Rsrc, ...
    'CoordRefSysCode', 32635, ...
    'TiffTags', struct(...
       'Photometric',Tiff.Photometric.MinIsBlack, ...
       'Compression','LZW'...
    )...
);


% ------------------------------------------------------- helper function
function out = glcmStats(win,L,offsets)
% Returns 1×1×6 texture vector for ONE window.
% Windows that touch NoData (0) are passed through as NaN.

% ---- 2a.  Skip NoData windows -------------------------------------------
if any(win(:)==0)
    out = NaN(1,1,6);    % SNAP writes NoData in this case
    return
end

win = uint8(win);        % 1 … L integers

% ---- 2b.  Build integer GLCMs and use them directly in graycoprops ------
glcms = graycomatrix(win,'NumLevels',L,'Offset',offsets,'Symmetric',true);

% built-in stats need the RAW counts ------------
p      = graycoprops(glcms,{'Contrast','Correlation','Energy','Homogeneity'});
contrast = mean(p.Contrast);
corr     = mean(p.Correlation);
energy   = mean(p.Energy);
homog    = mean(p.Homogeneity);

% ---- 2c.  Convert to probability for custom stats -----------------------
glcmsP = bsxfun(@rdivide,glcms, sum(sum(glcms,1),2) );   % normalise

g      = (1:L)';   % grey-level vector
K = size(glcmsP,3);
% 1) make an [L×1×K] rep of (g - mu_k).^2

% 2) weight the joint probabilities, then sum over i and j:

% varOffsets is [K×1] vector of variances for each offset
mu     = sum(bsxfun(@times, glcmsP, g),1);
mu     = squeeze(sum(mu,2));
d2 = reshape( (g - mu').^2, [L 1 K] );
varOffsets = squeeze( sum( sum( bsxfun(@times, d2, glcmsP), 1 ), 2 ) );  
meanTx = mean(mu);

varTx = mean(varOffsets);

out = cat(3, contrast, homog, energy, meanTx, varTx, corr);
end

