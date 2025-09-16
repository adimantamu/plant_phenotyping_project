<template>
  <div class="plant-timeline">
    <div class="timeline-header">
      <div class="header-content">
        <div>
          <h2>Plant Timeline Analysis</h2>
          <p>{{ plantId.label }} - {{ species }}</p>
        </div>
      </div>
    </div>

    <div class="timeline-content">
      <!-- Chart and Configuration Container -->
      <div class="chart-and-config">
        <!-- Chart Container -->
        <div class="chart-container">
          <div v-if="isLoadingTimeline" class="loading-overlay">
            <div class="loading-spinner"></div>
            <p>Loading timeline data...</p>
          </div>
          <div v-else-if="!hasDataLoaded" class="no-data-overlay">
            <p>Select a feature type and specific feature to load data</p>
          </div>
          <canvas v-else ref="timelineChart" width="800" height="400"></canvas>
        </div>
        
        <!-- Configuration Panel -->
        <div class="config-panel" :class="{ 'disabled': isLoadingTimeline }">
          <h3>Display Configuration</h3>
          
          <!-- Feature Selection -->
          <div class="config-group">
            <label>Feature Type:</label>
            <select v-model="selectedFeatureType" @change="onFeatureTypeChange">
              <option value="">Select Feature Type</option>
              <option value="vegetation">Vegetation Index</option>
              <option value="texture">Texture Feature</option>
              <option value="morphology">Morphology Feature</option>
            </select>
          </div>
          
          <!-- Vegetation Index Selection -->
          <div v-if="selectedFeatureType === 'vegetation'" class="config-group">
            <label>Vegetation Index:</label>
            <select v-model="selectedFeature" @change="onFeatureChange">
              <option value="">Select Vegetation Index</option>
              <option v-for="index in availableVegetationIndices" :key="index.value" :value="index.value">
                {{ index.label }}
              </option>
            </select>
            <div v-if="selectedFeature" class="feature-description">
              <small>
                <span v-if="selectedFeature === 'NDVI'">Normalized Difference Vegetation Index - Measures vegetation health and density</span>
                <span v-else-if="selectedFeature === 'EVI2'">Enhanced Vegetation Index 2 - Improved vegetation index with reduced atmospheric effects</span>
                <span v-else-if="selectedFeature === 'GNDVI'">Green Normalized Difference Vegetation Index - Uses green band for vegetation assessment</span>
                <span v-else-if="selectedFeature === 'NDRE'">Normalized Difference Red Edge - Sensitive to chlorophyll content</span>
                <span v-else-if="selectedFeature === 'OSAVI'">Optimized Soil Adjusted Vegetation Index - Accounts for soil background</span>
                <span v-else-if="selectedFeature === 'MSAVI'">Modified Soil Adjusted Vegetation Index - Improved soil adjustment</span>
                <span v-else-if="selectedFeature === 'GEMI'">Global Environmental Monitoring Index - Less sensitive to atmospheric effects</span>
                <span v-else-if="selectedFeature === 'ARVI'">Atmospherically Resistant Vegetation Index - Reduces atmospheric effects</span>
                <span v-else-if="selectedFeature === 'SAVI'">Soil Adjusted Vegetation Index - Accounts for soil brightness</span>
                <span v-else-if="selectedFeature === 'TVI'">Transformed Vegetation Index - Square root transformation of NDVI</span>
                <span v-else>Vegetation index for plant health and growth monitoring</span>
              </small>
            </div>
          </div>
          
          <!-- Texture Band Selection -->
          <div v-if="selectedFeatureType === 'texture'" class="config-group">
            <label>Texture Band:</label>
            <select v-model="selectedTextureBand" @change="onTextureBandChange">
              <option value="">Select Band</option>
              <option v-for="band in availableTextureBands" :key="band.value" :value="band.value">
                {{ band.label }}
              </option>
            </select>
          </div>
          
          <!-- Texture Type Selection -->
          <div v-if="selectedFeatureType === 'texture' && selectedTextureBand" class="config-group">
            <label>Texture Type:</label>
            <select v-model="selectedTextureType" @change="onFeatureChange">
              <option value="">Select Type</option>
              <option v-for="type in availableTextureTypes" :key="type.value" :value="type.value">
                {{ type.label }}
              </option>
            </select>
            <div v-if="selectedTextureType" class="texture-description">
              <small>
                <span v-if="selectedTextureType === 'lbp'">Local Binary Pattern - Texture descriptor for pattern analysis</span>
                <span v-else-if="selectedTextureType === 'hog'">Histogram of Oriented Gradients - Edge and orientation descriptor</span>
                <span v-else-if="selectedTextureType === 'lac1'">Lacunarity (Base Window) - Texture heterogeneity at base scale</span>
                <span v-else-if="selectedTextureType === 'lac2'">Lacunarity (Multi-scale) - Average heterogeneity across scales</span>
                <span v-else-if="selectedTextureType === 'lac3'">DBC Lacunarity - Deep learning-based lacunarity</span>
                <span v-else-if="selectedTextureType === 'ehd_map'">Edge Histogram Descriptor - Distribution of edge directions</span>
              </small>
            </div>
          </div>
          
          <!-- Morphology Feature Selection -->
          <div v-if="selectedFeatureType === 'morphology'" class="config-group">
            <label>Morphology Feature:</label>
            <select v-model="selectedFeature" @change="onFeatureChange">
              <option value="">Select Morphology Feature</option>
              <option v-for="feature in availableMorphologyFeatures" :key="feature.value" :value="feature.value">
                {{ feature.label }}
              </option>
            </select>
            <div v-if="selectedFeature" class="feature-description">
              <small>
                <span v-if="selectedFeature === 'size_area'">Plant area in pixels - Overall size measurement</span>
                <span v-else-if="selectedFeature === 'size_perimeter'">Plant perimeter - Boundary length measurement</span>
                <span v-else-if="selectedFeature === 'size_width'">Plant width - Horizontal extent measurement</span>
                <span v-else-if="selectedFeature === 'size_height'">Plant height - Vertical extent measurement</span>
                <span v-else-if="selectedFeature === 'size_num_leaves'">Number of leaves - Leaf count</span>
                <span v-else-if="selectedFeature === 'size_num_branches'">Number of branches - Branch count</span>
                <span v-else-if="selectedFeature === 'size_solidity'">Solidity - Ratio of plant area to convex hull area</span>
                <span v-else-if="selectedFeature === 'size_ellipse_eccentricity'">Ellipse eccentricity - Shape elongation measure</span>
                <span v-else>Morphological feature for plant structure analysis</span>
              </small>
            </div>
          </div>
          
          <!-- Date Range Selection -->
          <div class="config-group">
            <label>Date Range:</label>
            <div class="date-range">
              <select v-model="startDate" @change="updateChart">
                <option value="">Start Date</option>
                <option v-for="date in availableDates" :key="date" :value="date">
                  {{ formatDate(date) }}
                </option>
              </select>
              <span>to</span>
              <select v-model="endDate" @change="updateChart">
                <option value="">End Date</option>
                <option v-for="date in availableDates" :key="date" :value="date">
                  {{ formatDate(date) }}
                </option>
              </select>
            </div>
          </div>
          
          <!-- Statistics Display Options -->
          <div class="config-group">
            <label>Statistics Display:</label>
            <div class="checkbox-group-two-columns">
              <div class="checkbox-column">
                <label>
                  <input type="checkbox" v-model="showMean" @change="updateChart" />
                  Mean
                </label>
                <label>
                  <input type="checkbox" v-model="showMedian" @change="updateChart" />
                  Median
                </label>
                <label>
                  <input type="checkbox" v-model="showStd" @change="updateChart" />
                  St. Dev.
                </label>
                <label>
                  <input type="checkbox" v-model="showQ25" @change="updateChart" />
                  Q25
                </label>
              </div>
              <div class="checkbox-column">
                <label>
                  <input type="checkbox" v-model="showQ75" @change="updateChart" />
                  Q75
                </label>
                <label>
                  <input type="checkbox" v-model="showMin" @change="updateChart" />
                  Min
                </label>
                <label>
                  <input type="checkbox" v-model="showMax" @change="updateChart" />
                  Max
                </label>
              </div>
            </div>
          </div>
          
          <!-- Image Display Options -->
          <div class="config-group">
            <label>Image Display:</label>
            <div class="checkbox-group-two-columns">
              <div class="checkbox-column">
                <label>
                  <input type="checkbox" v-model="showImages" @change="updateChart" />
                  Show Images on Chart
                </label>
              </div>
            </div>
          </div>
          
          <div v-if="showImages" class="config-group">
            <label>Number of Images:</label>
            <select v-model="numImages" @change="updateChart">
              <option value="3">3 Images</option>
              <option value="5">5 Images</option>
              <option value="7">7 Images</option>
              <option value="10">10 Images</option>
              <option value="15">15 Images</option>
            </select>
          </div>
          
          <div v-if="showImages" class="config-group">
            <label>Image Size:</label>
            <select v-model="imageSize" @change="updateChart">
              <option value="small">Small (30px)</option>
              <option value="medium">Medium (50px)</option>
              <option value="large">Large (70px)</option>
              <option value="xlarge">Extra Large (100px)</option>
            </select>
          </div>
          
          <!-- Statistics Summary -->
          <div v-if="currentData.length > 0" class="stats-summary">
            <h4>Statistics Summary</h4>
            <div class="stat-item">
              <span>Data Points:</span>
              <span>{{ currentData.length }}</span>
            </div>
            <div class="stat-item">
              <span>Date Range:</span>
              <span>{{ formatDate(currentData[0]?.date) }} - {{ formatDate(currentData[currentData.length - 1]?.date) }}</span>
            </div>
            <div class="stat-item">
              <span>Mean Range:</span>
              <span>{{ formatValue(minMean) }} - {{ formatValue(maxMean) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import Chart from 'chart.js/auto';
import { getVegetationTimeline, getTextureTimeline, getMorphologyTimeline, getPlantDates } from '@/api.js';

export default {
  name: 'PlantTimeline',
  props: {
    species: {
      type: String,
      required: true
    },
    plantId: {
      type: [String, Object],
      required: true
    },
    analysisDate: {
      type: [String, Object],
      default: null
    }
  },
  
  data() {
    return {
      chart: null,
      loading: false,
      vegetationData: null,
      textureData: null,
      morphologyData: null,
      plantDates: [],
      isLoadingTimeline: false,
      selectedFeatureType: 'vegetation',
      selectedFeature: '',
      selectedTextureBand: '',
      selectedTextureType: '',
      showMean: true,
      showMedian: true,
      showStd: false,
      showQ25: false,
      showQ75: false,
      showMin: false,
      showMax: false,
      showImages: false,
      numImages: 5,
      imageSize: 'medium',
      startDate: '',
      endDate: '',
      availableTextureTypes: [],
      currentData: []
    };
  },
  
  computed: {
    // Helper computed property to get the actual plantId value
    actualPlantId() {
      if (typeof this.plantId === 'string') {
        return this.plantId;
      } else if (this.plantId && typeof this.plantId === 'object' && this.plantId.value) {
        return this.plantId.value;
      }
      return this.plantId;
    },

    availableVegetationIndices() {
      return [
        { value: 'NDVI', label: 'NDVI (Normalized Difference Vegetation Index)' },
        { value: 'EVI2', label: 'EVI2 (Enhanced Vegetation Index 2)' },
        { value: 'GNDVI', label: 'GNDVI (Green Normalized Difference Vegetation Index)' },
        { value: 'NDRE', label: 'NDRE (Normalized Difference Red Edge)' },
        { value: 'OSAVI', label: 'OSAVI (Optimized Soil Adjusted Vegetation Index)' },
        { value: 'MSAVI', label: 'MSAVI (Modified Soil Adjusted Vegetation Index)' },
        { value: 'GEMI', label: 'GEMI (Global Environmental Monitoring Index)' },
        { value: 'ARVI', label: 'ARVI (Atmospherically Resistant Vegetation Index)' },
        { value: 'SAVI', label: 'SAVI (Soil Adjusted Vegetation Index)' },
        { value: 'TVI', label: 'TVI (Transformed Vegetation Index)' },
        { value: 'ARI', label: 'ARI (Anthocyanin Reflectance Index)' },
        { value: 'ARI2', label: 'ARI2 (Anthocyanin Reflectance Index 2)' },
        { value: 'AVI', label: 'AVI (Advanced Vegetation Index)' },
        { value: 'CCCI', label: 'CCCI (Canopy Chlorophyll Content Index)' },
        { value: 'CIgreen', label: 'CIgreen (Chlorophyll Index Green)' },
        { value: 'CIRE', label: 'CIRE (Chlorophyll Index Red Edge)' },
        { value: 'CVI', label: 'CVI (Chlorophyll Vegetation Index)' },
        { value: 'DSWI4', label: 'DSWI4 (Drought Stress Water Index 4)' },
        { value: 'DVI', label: 'DVI (Difference Vegetation Index)' },
        { value: 'ExR', label: 'ExR (Excess Red)' },
        { value: 'GRNDVI', label: 'GRNDVI (Green Red Normalized Difference Vegetation Index)' },
        { value: 'GRVI', label: 'GRVI (Green Red Vegetation Index)' },
        { value: 'GOSAVI', label: 'GOSAVI (Green Optimized Soil Adjusted Vegetation Index)' },
        { value: 'GSAVI', label: 'GSAVI (Green Soil Adjusted Vegetation Index)' },
        { value: 'IPVI', label: 'IPVI (Infrared Percentage Vegetation Index)' },
        { value: 'LCI', label: 'LCI (Leaf Chlorophyll Index)' },
        { value: 'MCARI', label: 'MCARI (Modified Chlorophyll Absorption in Reflectance Index)' },
        { value: 'MCARI1', label: 'MCARI1 (Modified Chlorophyll Absorption in Reflectance Index 1)' },
        { value: 'MCARI2', label: 'MCARI2 (Modified Chlorophyll Absorption in Reflectance Index 2)' },
        { value: 'MGRVI', label: 'MGRVI (Modified Green Red Vegetation Index)' },
        { value: 'MSR', label: 'MSR (Modified Simple Ratio)' },
        { value: 'MTVI1', label: 'MTVI1 (Modified Triangular Vegetation Index 1)' },
        { value: 'MTVI2', label: 'MTVI2 (Modified Triangular Vegetation Index 2)' },
        { value: 'NDWI', label: 'NDWI (Normalized Difference Water Index)' },
        { value: 'NGRDI', label: 'NGRDI (Normalized Green Red Difference Index)' },
        { value: 'NLI', label: 'NLI (Nonlinear Vegetation Index)' },
        { value: 'PVI', label: 'PVI (Perpendicular Vegetation Index)' },
        { value: 'RDVI', label: 'RDVI (Renormalized Difference Vegetation Index)' },
        { value: 'RI', label: 'RI (Redness Index)' },
        { value: 'RRI1', label: 'RRI1 (Red Edge Ratio Index 1)' },
        { value: 'SIPI2', label: 'SIPI2 (Structure Insensitive Pigment Index 2)' },
        { value: 'SR', label: 'SR (Simple Ratio)' },
        { value: 'TCARI', label: 'TCARI (Transformed Chlorophyll Absorption in Reflectance Index)' },
        { value: 'TCARIOSAVI', label: 'TCARIOSAVI (TCARI/OSAVI)' },
        { value: 'TNDVI', label: 'TNDVI (Transformed Normalized Difference Vegetation Index)' },
        { value: 'TSAVI', label: 'TSAVI (Transformed Soil Adjusted Vegetation Index)' },
        { value: 'WDVI', label: 'WDVI (Weighted Difference Vegetation Index)' }
      ];
    },

    availableTextureBands() {
      return [
        { value: 'color', label: 'Color (RGB Composite)' },
        { value: 'green', label: 'Green Band' },
        { value: 'nir', label: 'NIR (Near-Infrared)' },
        { value: 'pca', label: 'PCA (Principal Component Analysis)' },
        { value: 'red_edge', label: 'Red Edge' },
        { value: 'red', label: 'Red Band' }
      ];
    },

    availableMorphologyFeatures() {
      return [
        { value: 'size_area', label: 'Plant Area' },
        { value: 'size_perimeter', label: 'Plant Perimeter' },
        { value: 'size_width', label: 'Plant Width' },
        { value: 'size_height', label: 'Plant Height' },
        { value: 'size_num_leaves', label: 'Number of Leaves' },
        { value: 'size_num_branches', label: 'Number of Branches' },
        { value: 'size_solidity', label: 'Solidity' },
        { value: 'size_convex_hull_area', label: 'Convex Hull Area' },
        { value: 'size_longest_path', label: 'Longest Path' },
        { value: 'size_ellipse_major_axis', label: 'Ellipse Major Axis' },
        { value: 'size_ellipse_minor_axis', label: 'Ellipse Minor Axis' },
        { value: 'size_ellipse_angle', label: 'Ellipse Angle' },
        { value: 'size_ellipse_eccentricity', label: 'Ellipse Eccentricity' }
      ];
    },

    
    selectedImages() {
      if (!this.showImages || !this.currentData.length) return [];
      
      const dataWithImages = this.currentData.filter(d => d.image_key);
      
      if (dataWithImages.length <= this.numImages) {
        return dataWithImages.map(d => ({
          date: d.date,
          url: d.image_key
        }));
      }
      
      // Select evenly spaced images
      const step = Math.floor(dataWithImages.length / this.numImages);
      const selectedData = [];
      for (let i = 0; i < this.numImages; i++) {
        const index = i * step;
        if (index < dataWithImages.length) {
          selectedData.push(dataWithImages[index]);
        }
      }
      
      return selectedData.map(d => ({
        date: d.date,
        url: d.image_key
      }));
    },
    
    minMean() {
      if (!this.currentData.length) return 0;
      return Math.min(...this.currentData.map(d => d.mean));
    },
    
    maxMean() {
      if (!this.currentData.length) return 0;
      return Math.max(...this.currentData.map(d => d.mean));
    },

    availableDates() {
      // Get dates from the actual timeline data
      const vegDates = this.vegetationData?.map(v => v.date) || [];
      const textureDates = this.textureData?.map(t => t.date) || [];
      const allDates = [...new Set([...vegDates, ...textureDates])].sort();
      return allDates.length > 0 ? allDates : this.plantDates;
    },

    hasImages() {
      return this.currentData.some(d => d.image_key);
    },

    hasDataLoaded() {
      return this.vegetationData || this.textureData || this.morphologyData;
    }
  },
  
  watch: {
    // Temporarily disable data watchers to test if they're causing the issue
    // vegetationData: {
    //   handler(newData) {
    //     console.log('PlantTimeline: vegetationData changed:', newData);
    //     if (newData) {
    //       this.initializeDates();
    //       this.$nextTick(() => {
    //         if (this.chart) {
    //           this.updateChart();
    //         }
    //       });
    //     }
    //   },
    //   immediate: true
    // },
    
    // textureData: {
    //   handler(newData) {
    //     console.log('PlantTimeline: textureData changed:', newData);
    //     if (newData) {
    //       this.initializeDates();
    //       this.$nextTick(() => {
    //         if (this.chart) {
    //           this.updateChart();
    //         }
    //       });
    //     }
    //   },
    //   immediate: true
    // },
    
    // morphologyData: {
    //   handler(newData) {
    //     console.log('PlantTimeline: morphologyData changed:', newData);
    //     if (newData) {
    //       this.initializeDates();
    //       this.$nextTick(() => {
    //         if (this.chart) {
    //           this.updateChart();
    //         }
    //       });
    //     }
    //   },
    //   immediate: true
    // },
    
    selectedFeatureType: {
      handler(newType) {
        console.log('PlantTimeline: selectedFeatureType changed to:', newType);
        // Auto-load data when switching to morphology tab
        if (newType === 'morphology' && this.selectedFeature) {
          console.log('Auto-loading morphology data...');
          this.loadTimelineData().then(() => {
            this.$nextTick(() => {
              if (!this.chart) {
                this.initializeChart();
              }
              this.updateChart();
            });
          });
        }
      }
    }
  },
  
  mounted() {
    // Load plant dates first
    this.loadPlantDates();
    
    // Initialize chart after DOM is ready
    this.$nextTick(() => {
      this.initializeChart();
    });
  },
  
  // Use activated hook for when component becomes visible (useful for tab switching)
  activated() {
    // Only load plant dates if not already loaded
    if (this.plantDates.length === 0 && !this.isLoadingTimeline) {
      this.loadPlantDates();
    }
  },
  
  beforeUnmount() {
    if (this.chart) {
      this.chart.destroy();
    }
  },
  
  methods: {
    async loadPlantDates() {
      try {
        console.log('Loading plant dates for:', this.species, this.actualPlantId);
        const response = await getPlantDates(this.species, this.actualPlantId);
        this.plantDates = response.dates || [];
        console.log('Plant dates loaded:', this.plantDates);
        
        // Initialize date range after loading plant dates
        this.initializeDates();
      } catch (error) {
        console.error('Error loading plant dates:', error);
        this.plantDates = [];
      }
    },
    
    async loadTimelineData() {
      if (this.isLoadingTimeline) {
        console.log('Already loading timeline data, skipping...');
        return;
      }
      
      this.isLoadingTimeline = true;
      console.log('Starting to load timeline data...');
      
      try {
        console.log('Loading timeline data for:', this.species, this.actualPlantId);
        
        // Load vegetation data for the selected feature
        if (this.selectedFeatureType === 'vegetation' && this.selectedFeature) {
          console.log('Loading vegetation data for feature:', this.selectedFeature);
          const vegResponse = await getVegetationTimeline(this.species, this.actualPlantId, this.selectedFeature);
          this.vegetationData = vegResponse.timeline || [];
          console.log('Vegetation data loaded:', vegResponse);
        }
        
        // Load texture data for the selected band and type
        if (this.selectedFeatureType === 'texture' && this.selectedTextureBand && this.selectedTextureType) {
          console.log('Loading texture data for:', {
            species: this.species,
            plantId: this.actualPlantId,
            band: this.selectedTextureBand,
            type: this.selectedTextureType
          });
          const textureResponse = await getTextureTimeline(this.species, this.actualPlantId, this.selectedTextureBand, this.selectedTextureType);
          console.log('Raw texture response:', textureResponse);
          this.textureData = textureResponse.timeline || textureResponse || [];
          console.log('Processed texture data:', this.textureData);
        }
        
        // Load morphology data for the selected feature
        if (this.selectedFeatureType === 'morphology' && this.selectedFeature) {
          console.log('Loading morphology data for feature:', this.selectedFeature);
          const morphResponse = await getMorphologyTimeline(this.species, this.actualPlantId, this.selectedFeature);
          this.morphologyData = morphResponse.timeline || [];
          console.log('Morphology data loaded:', morphResponse);
        }
        
        console.log('Timeline data loading completed');
        
      } catch (error) {
        console.error('Error loading timeline data:', error);
        // Clear data on error
        this.vegetationData = null;
        this.textureData = null;
        this.morphologyData = null;
      } finally {
        this.isLoadingTimeline = false;
        console.log('Loading state reset');
      }
    },
    
    
    initializeChart() {
      if (!this.$refs.timelineChart) {
        console.warn('Canvas element not found, chart initialization skipped');
        return false;
      }
      
      // Destroy existing chart if it exists
      if (this.chart) {
        this.chart.destroy();
        this.chart = null;
      }
      
      const ctx = this.$refs.timelineChart.getContext('2d');
      
      // Register custom plugin for clickable image rendering
      Chart.register({
        id: 'imagePlugin',
        beforeDraw: (chart) => {
          if (!this.showImages || !this.currentData.length) return;
          
          const ctx = chart.ctx;
          const selectedImages = this.selectedImages;
          
          selectedImages.forEach((imageData) => {
            const datasetIndex = 0; // Use first dataset for positioning
            const dataIndex = this.currentData.findIndex(d => d.date === imageData.date);
            
            if (dataIndex === -1) return;
            
            const meta = chart.getDatasetMeta(datasetIndex);
            const point = meta.data[dataIndex];
            
            if (!point) return;
            
            // Get image size based on selection
            const sizeMap = {
              'small': 30,
              'medium': 50,
              'large': 70,
              'xlarge': 100
            };
            const imageSize = sizeMap[this.imageSize] || 50;
            
            // Create image element
            const img = new Image();
            img.onload = () => {
              const x = point.x;
              const y = point.y - imageSize - 15; // Position above point
              
              // Draw image background
              ctx.save();
              ctx.fillStyle = 'rgba(255, 255, 255, 0.95)';
              ctx.fillRect(x - imageSize/2, y, imageSize, imageSize);
              
              // Draw image
              ctx.drawImage(img, x - imageSize/2, y, imageSize, imageSize);
              
              // Draw border
              ctx.strokeStyle = '#4ade80';
              ctx.lineWidth = 2;
              ctx.strokeRect(x - imageSize/2, y, imageSize, imageSize);
              
              // Draw date label
              ctx.fillStyle = '#333';
              ctx.font = '10px Arial';
              ctx.textAlign = 'center';
              ctx.fillText(this.formatDate(imageData.date), x, y + imageSize + 12);
              
              ctx.restore();
            };
            img.onerror = () => {
              // Draw placeholder if image fails to load
              ctx.save();
              const x = point.x;
              const y = point.y - imageSize - 15;
              
              ctx.fillStyle = 'rgba(200, 200, 200, 0.8)';
              ctx.fillRect(x - imageSize/2, y, imageSize, imageSize);
              
              ctx.strokeStyle = '#999';
              ctx.lineWidth = 1;
              ctx.strokeRect(x - imageSize/2, y, imageSize, imageSize);
              
              ctx.fillStyle = '#666';
              ctx.font = '10px Arial';
              ctx.textAlign = 'center';
              ctx.fillText('No Image', x, y + imageSize/2);
              ctx.fillText(this.formatDate(imageData.date), x, y + imageSize + 12);
              
              ctx.restore();
            };
            img.src = imageData.url;
          });
        }
      });
      
      this.chart = new Chart(ctx, {
        type: 'line',
        data: {
          labels: [],
          datasets: []
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          interaction: {
            intersect: false,
            mode: 'index'
          },
          plugins: {
            title: {
              display: true,
              text: 'Plant Timeline Analysis',
              font: {
                size: 16,
                weight: 'bold',
                color: 'white'
              }
            },
            legend: {
              display: true,
              position: 'top',
              labels: {
                color: 'white',
                font: {
                  size: 12
                }
              }
            },
            tooltip: {
              backgroundColor: 'rgba(0, 0, 0, 0.8)',
              titleColor: 'white',
              bodyColor: 'white',
              callbacks: {
                title: (context) => {
                  return `Date: ${context[0].label}`;
                },
                label: (context) => {
                  return `${context.dataset.label}: ${this.formatValue(context.parsed.y)}`;
                },
                afterBody: (context) => {
                  const dataIndex = context[0].dataIndex;
                  const dataPoint = this.currentData[dataIndex];
                  if (dataPoint && dataPoint.image_key) {
                    return [`Image: Available`];
                  }
                  return [];
                }
              }
            }
          },
          scales: {
            x: {
              title: {
                display: true,
                text: 'Date',
                font: {
                  weight: 'bold',
                  color: 'white'
                }
              },
              ticks: {
                maxRotation: 45,
                color: 'white'
              },
              grid: {
                color: 'rgba(255, 255, 255, 0.1)'
              }
            },
            y: {
              title: {
                display: true,
                text: 'Value',
                font: {
                  weight: 'bold',
                  color: 'white'
                }
              },
              ticks: {
                color: 'white'
              },
              grid: {
                color: 'rgba(255, 255, 255, 0.1)'
              }
            }
          }
        }
      });
      
      // Add click event handler for images
      this.$refs.timelineChart.addEventListener('click', (event) => {
        if (!this.showImages || !this.currentData.length) return;
        
        const rect = this.$refs.timelineChart.getBoundingClientRect();
        const x = event.clientX - rect.left;
        const y = event.clientY - rect.top;
        
        // Check if click is on an image
        const selectedImages = this.selectedImages;
        const sizeMap = {
          'small': 30,
          'medium': 50,
          'large': 70,
          'xlarge': 100
        };
        const imageSize = sizeMap[this.imageSize] || 50;
        
        selectedImages.forEach((imageData) => {
          const dataIndex = this.currentData.findIndex(d => d.date === imageData.date);
          if (dataIndex === -1) return;
          
          const meta = this.chart.getDatasetMeta(0);
          const point = meta.data[dataIndex];
          
          if (!point) return;
          
          const imageX = point.x;
          const imageY = point.y - imageSize - 15;
          
          // Check if click is within image bounds
          if (x >= imageX - imageSize/2 && x <= imageX + imageSize/2 &&
              y >= imageY && y <= imageY + imageSize) {
            this.showFullImage(imageData.url, imageData.date);
          }
        });
      });
      
      console.log('Chart initialized successfully');
      return true;
    },
    
    initializeDates() {
      if (this.plantDates.length > 0) {
        this.startDate = this.plantDates[0];
        this.endDate = this.plantDates[this.plantDates.length - 1];
        console.log('Initialized date range:', { startDate: this.startDate, endDate: this.endDate });
      } else {
        console.log('No plant dates available for initialization');
      }
    },
    
    toggleImages() {
      this.showImages = !this.showImages;
    },
    
    
    onTextureBandChange() {
      console.log('Texture band changed to:', this.selectedTextureBand);
      
      // Clear texture data when band changes
      this.textureData = null;
      // Clear the chart if it exists
      if (this.chart) {
        this.chart.data.labels = [];
        this.chart.data.datasets = [];
        this.chart.update();
      }
      this.updateTextureFeatures();
    },
    
    updateTextureFeatures() {
      if (!this.selectedTextureBand) {
        this.availableTextureTypes = [];
        this.selectedTextureType = '';
        return;
      }
      
      // Available texture features based on the analysis pipeline
      this.availableTextureTypes = [
        { value: 'lbp', label: 'LBP (Local Binary Pattern)' },
        { value: 'hog', label: 'HOG (Histogram of Oriented Gradients)' },
        { value: 'lac1', label: 'Lac1 (Lacunarity - Base Window)' },
        { value: 'lac2', label: 'Lac2 (Lacunarity - Multi-scale)' },
        { value: 'lac3', label: 'Lac3 (DBC Lacunarity)' },
        { value: 'ehd_map', label: 'EHD (Edge Histogram Descriptor)' }
      ];
      this.selectedTextureType = '';
    },
    
    onFeatureTypeChange() {
      console.log('Feature type changed to:', this.selectedFeatureType);
      this.selectedFeature = '';
      this.selectedTextureBand = '';
      this.selectedTextureType = '';
      // Clear existing data when feature type changes
      this.vegetationData = null;
      this.textureData = null;
      this.morphologyData = null;
      // Clear the chart if it exists
      if (this.chart) {
        this.chart.data.labels = [];
        this.chart.data.datasets = [];
        this.chart.update();
      }
    },
    
    async onFeatureChange() {
      console.log('Feature change triggered:', {
        selectedFeatureType: this.selectedFeatureType,
        selectedFeature: this.selectedFeature,
        selectedTextureBand: this.selectedTextureBand,
        selectedTextureType: this.selectedTextureType
      });
      
      // Automatically load data when feature changes
      if (this.selectedFeatureType === 'vegetation' && this.selectedFeature) {
        console.log('Loading vegetation data...');
        await this.loadTimelineData();
        console.log('Vegetation data after loading:', this.vegetationData);
        this.initializeDates();
        this.$nextTick(() => {
          if (!this.chart) {
            this.initializeChart();
          }
          this.updateChart();
        });
      } else if (this.selectedFeatureType === 'texture' && this.selectedTextureBand && this.selectedTextureType) {
        console.log('Loading texture data...');
        await this.loadTimelineData();
        console.log('Texture data after loading:', this.textureData);
        this.initializeDates();
        this.$nextTick(() => {
          if (!this.chart) {
            this.initializeChart();
          }
          this.updateChart();
        });
      } else if (this.selectedFeatureType === 'morphology' && this.selectedFeature) {
        console.log('Loading morphology data...');
        await this.loadTimelineData();
        console.log('Morphology data after loading:', this.morphologyData);
        this.initializeDates();
        this.$nextTick(() => {
          if (!this.chart) {
            this.initializeChart();
          }
          this.updateChart();
        });
      } else {
        console.log('Incomplete selection - not loading data');
      }
    },
    
    updateChart() {
      if (!this.chart) {
        console.warn('Chart not initialized, cannot update');
        return;
      }
      
      this.loading = true;
      console.log('Updating chart...');
      console.log('Current state:', {
        selectedFeatureType: this.selectedFeatureType,
        selectedFeature: this.selectedFeature,
        selectedTextureBand: this.selectedTextureBand,
        selectedTextureType: this.selectedTextureType,
        vegetationData: this.vegetationData,
        textureData: this.textureData,
        morphologyData: this.morphologyData
      });
      
      try {
        const data = this.getChartData();
        console.log('Chart data:', data);
        
        if (data.labels.length === 0) {
          console.warn('No data to display in chart - returning empty data');
          // Clear the chart
          this.chart.data.labels = [];
          this.chart.data.datasets = [];
          this.chart.update();
          return;
        }
        
        this.chart.data.labels = data.labels;
        this.chart.data.datasets = data.datasets;
        
        // Update chart title
        this.chart.options.plugins.title.text = this.getChartTitle();
        
        this.chart.update('active');
        console.log('Chart updated successfully with', data.labels.length, 'data points');
      } catch (error) {
        console.error('Error updating chart:', error);
      } finally {
        this.loading = false;
      }
    },
    
    getChartData() {
      let timelineData = [];
      
      console.log('Getting chart data for:', {
        selectedFeatureType: this.selectedFeatureType,
        selectedFeature: this.selectedFeature,
        selectedTextureBand: this.selectedTextureBand,
        selectedTextureType: this.selectedTextureType,
        vegetationData: this.vegetationData,
        textureData: this.textureData,
        plantDates: this.plantDates
      });
      
      if (this.selectedFeatureType === 'vegetation') {
        if (!this.selectedFeature || !this.vegetationData) {
          console.log('No vegetation data or feature selected');
          return { labels: [], datasets: [] };
        }
        timelineData = this.vegetationData.filter(v => 
          this.isDateInRange(v.date)
        );
        console.log('Filtered vegetation timeline data:', timelineData);
      } else if (this.selectedFeatureType === 'texture') {
        if (!this.selectedTextureBand || !this.selectedTextureType || !this.textureData) {
          console.log('No texture data or band/type selected:', {
            selectedTextureBand: this.selectedTextureBand,
            selectedTextureType: this.selectedTextureType,
            textureData: this.textureData
          });
          return { labels: [], datasets: [] };
        }
        console.log('Raw texture data before filtering:', this.textureData);
        timelineData = this.textureData.filter(t => 
          this.isDateInRange(t.date)
        );
        console.log('Filtered texture timeline data:', timelineData);
      } else if (this.selectedFeatureType === 'morphology') {
        if (!this.selectedFeature || !this.morphologyData) {
          console.log('No morphology data or feature selected:', {
            selectedFeature: this.selectedFeature,
            morphologyData: this.morphologyData
          });
          return { labels: [], datasets: [] };
        }
        console.log('Raw morphology data before filtering:', this.morphologyData);
        timelineData = this.morphologyData.filter(m => 
          this.isDateInRange(m.date)
        );
        console.log('Filtered morphology timeline data:', timelineData);
      }
      
      // Sort by date
      timelineData.sort((a, b) => new Date(a.date) - new Date(b.date));
      
      // Store current data for computed properties
      this.currentData = timelineData;
      
      const labels = timelineData.map(d => this.formatDate(d.date));
      
      const datasets = [];
      
      if (this.showMean) {
        datasets.push({
          label: 'Mean',
          data: timelineData.map(d => d.mean),
          borderColor: 'rgb(75, 192, 192)',
          backgroundColor: 'rgba(75, 192, 192, 0.2)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: this.showThumbnails ? 0 : 4, // Hide points when showing thumbnails
          pointHoverRadius: 6,
          pointBackgroundColor: 'rgba(75, 192, 192, 1)',
          pointBorderColor: 'rgb(75, 192, 192)',
          pointBorderWidth: 2
        });
      }
      
      if (this.showMedian) {
        datasets.push({
          label: 'Median',
          data: timelineData.map(d => d.median),
          borderColor: 'rgb(255, 99, 132)',
          backgroundColor: 'rgba(255, 99, 132, 0.2)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }
      
      if (this.showStd && timelineData.length > 0) {
        datasets.push({
          label: 'Standard Deviation',
          data: timelineData.map(d => d.std),
          borderColor: 'rgba(255, 159, 64, 0.5)',
          backgroundColor: 'rgba(255, 159, 64, 0.1)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }

      if (this.showQ25 && timelineData.length > 0) {
        datasets.push({
          label: 'Q25',
          data: timelineData.map(d => d.q25),
          borderColor: 'rgba(153, 102, 255, 0.5)',
          backgroundColor: 'rgba(153, 102, 255, 0.1)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }

      if (this.showQ75 && timelineData.length > 0) {
        datasets.push({
          label: 'Q75',
          data: timelineData.map(d => d.q75),
          borderColor: 'rgba(255, 102, 204, 0.5)',
          backgroundColor: 'rgba(255, 102, 204, 0.1)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }

      if (this.showMin && timelineData.length > 0) {
        datasets.push({
          label: 'Min',
          data: timelineData.map(d => d.min),
          borderColor: 'rgba(255, 206, 86, 0.5)',
          backgroundColor: 'rgba(255, 206, 86, 0.1)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }

      if (this.showMax && timelineData.length > 0) {
        datasets.push({
          label: 'Max',
          data: timelineData.map(d => d.max),
          borderColor: 'rgba(255, 99, 132, 0.5)',
          backgroundColor: 'rgba(255, 99, 132, 0.1)',
          borderWidth: 2,
          tension: 0.1,
          pointRadius: 4,
          pointHoverRadius: 6
        });
      }
      
      return { labels, datasets };
    },
    
    getChartTitle() {
      if (this.selectedFeatureType === 'vegetation' && this.selectedFeature) {
        return `${this.selectedFeature} Timeline`;
      } else if (this.selectedFeatureType === 'texture' && this.selectedTextureBand && this.selectedTextureType) {
        return `${this.selectedTextureBand} ${this.selectedTextureType} Timeline`;
      }
      return 'Plant Timeline Analysis';
    },
    
    isDateInRange(date) {
      if (!this.startDate && !this.endDate) return true;
      if (this.startDate && date < this.startDate) return false;
      if (this.endDate && date > this.endDate) return false;
      return true;
    },
    
    formatDate(dateString) {
      if (!dateString) return '';
      const date = new Date(dateString);
      return date.toLocaleDateString();
    },
    
    formatValue(value) {
      if (typeof value === 'number') {
        return value.toFixed(4);
      }
      return value;
    },
    
    handleImageError(event) {
      event.target.src = 'https://via.placeholder.com/200x150?text=Image+Not+Available';
    },


    showFullImage(imageUrl, date) {
      // Create modal or use existing modal system
      const modal = document.createElement('div');
      modal.style.cssText = `
        position: fixed;
        top: 0;
        left: 0;
        width: 100%;
        height: 100%;
        background: rgba(0, 0, 0, 0.8);
        display: flex;
        align-items: center;
        justify-content: center;
        z-index: 1000;
        cursor: pointer;
      `;
      
      const img = document.createElement('img');
      img.src = imageUrl;
      img.style.cssText = `
        max-width: 90%;
        max-height: 90%;
        object-fit: contain;
        border-radius: 8px;
      `;
      
      const caption = document.createElement('div');
      caption.textContent = `Date: ${this.formatDate(date)}`;
      caption.style.cssText = `
        position: absolute;
        bottom: 20px;
        left: 50%;
        transform: translateX(-50%);
        color: white;
        font-size: 16px;
        background: rgba(0, 0, 0, 0.7);
        padding: 8px 16px;
        border-radius: 4px;
      `;
      
      modal.appendChild(img);
      modal.appendChild(caption);
      
      modal.addEventListener('click', () => {
        document.body.removeChild(modal);
      });
      
      document.body.appendChild(modal);
    }
  }
};
</script>

<style scoped>
.plant-timeline {
  height: 100%;
  display: flex;
  flex-direction: column;
  padding: 0;
  background: transparent;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
}

.timeline-header {
  margin-bottom: 20px;
}

.header-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  text-align: left;
}

.header-buttons {
  display: flex;
  gap: 10px;
}

.refresh-btn {
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.3);
  color: white;
  padding: 8px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 16px;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 40px;
  height: 40px;
}

.refresh-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.2);
  border-color: rgba(255, 255, 255, 0.5);
}

.refresh-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.images-btn {
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.3);
  color: white;
  padding: 8px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 16px;
  transition: all 0.2s ease;
  display: flex;
  align-items: center;
  justify-content: center;
  min-width: 40px;
  height: 40px;
}

.images-btn:hover:not(:disabled) {
  background: rgba(255, 255, 255, 0.2);
  border-color: rgba(255, 255, 255, 0.5);
}

.images-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.images-btn.active {
  background: rgba(255, 255, 255, 0.2);
  border-color: rgba(255, 255, 255, 0.5);
}

.timeline-header h2 {
  margin: 0 0 8px 0;
  color: white;
  font-size: 20px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.timeline-header p {
  margin: 0;
  color: rgba(255, 255, 255, 0.8);
  font-size: 14px;
}

.timeline-content {
  display: flex;
  flex-direction: column;
  flex: 1;
  gap: 20px;
  margin-bottom: 20px;
  min-height: 0;
}

.chart-and-config {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 0;
}

.chart-container {
  flex: 1;
  background: rgba(255, 255, 255, 0.33);
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  position: relative;
  height: 400px;
  border: 1px solid rgba(255, 255, 255, 0.2);
  min-height: 0;
}

.loading-overlay,
.no-data-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(255, 255, 255, 0.9);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  z-index: 10;
  border-radius: 12px;
}

.no-data-overlay {
  background: rgba(255, 255, 255, 0.8);
}

.no-data-overlay p {
  color: #666;
  font-size: 16px;
  margin-bottom: 16px;
}

.retry-btn,
.load-btn {
  background: #4ade80;
  color: #000;
  border: none;
  padding: 10px 20px;
  border-radius: 6px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s ease;
}

.retry-btn:hover,
.load-btn:hover {
  background: #22c55e;
}

.loading-spinner {
  width: 40px;
  height: 40px;
  border: 4px solid #f3f3f3;
  border-top: 4px solid #4ade80;
  border-radius: 50%;
  animation: spin 1s linear infinite;
  margin-bottom: 16px;
}

.loading-spinner.small {
  width: 20px;
  height: 20px;
  border-width: 2px;
  margin-bottom: 0;
}

@keyframes spin {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.config-panel {
  width: 320px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  height: fit-content;
  border: 1px solid rgba(255, 255, 255, 0.2);
  flex-shrink: 0;
  transition: opacity 0.3s ease;
}

.config-panel.disabled {
  opacity: 0.6;
  pointer-events: none;
}

.config-panel h3 {
  margin-top: 0;
  margin-bottom: 24px;
  color: white;
  font-size: 18px;
  font-weight: 600;
  border-bottom: 2px solid #4ade80;
  padding-bottom: 8px;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.config-group {
  margin-bottom: 20px;
}

.config-group label {
  display: block;
  margin-bottom: 8px;
  color: white;
  font-weight: 500;
  font-size: 14px;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.config-group select,
.config-group input[type="number"],
.config-group input[type="date"] {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid rgba(255, 255, 255, 0.3);
  border-radius: 6px;
  font-size: 14px;
  background: rgba(255, 255, 255, 0.1);
  color: white;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.config-group select:focus,
.config-group input:focus {
  outline: none;
  border-color: #4ade80;
  box-shadow: 0 0 0 3px rgba(74, 222, 128, 0.1);
  background: rgba(255, 255, 255, 0.15);
}

.config-group select option {
  background: #333;
  color: white;
}

.checkbox-group {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.checkbox-group-two-columns {
  display: flex;
  gap: 20px;
}

.checkbox-column {
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
}

.checkbox-group label,
.checkbox-column label {
  display: flex;
  align-items: center;
  gap: 10px;
  font-weight: normal;
  cursor: pointer;
  color: rgba(255, 255, 255, 0.8);
  transition: color 0.2s ease;
}

.checkbox-group label:hover,
.checkbox-column label:hover {
  color: #4ade80;
}

.checkbox-group input[type="checkbox"],
.checkbox-column input[type="checkbox"] {
  width: 18px;
  height: 18px;
  accent-color: #4ade80;
  cursor: pointer;
}

.date-range {
  display: flex;
  align-items: center;
  gap: 12px;
}

.date-range select {
  flex: 1;
}

.date-range span {
  color: rgba(255, 255, 255, 0.7);
  font-size: 12px;
  font-weight: 500;
}

.texture-description,
.feature-description {
  margin-top: 8px;
  padding: 8px;
  background: rgba(255, 255, 255, 0.05);
  border-radius: 4px;
  border-left: 3px solid #4ade80;
}

.texture-description small,
.feature-description small {
  color: rgba(255, 255, 255, 0.8);
  font-size: 11px;
  line-height: 1.4;
}

.stats-summary {
  margin-top: 24px;
  padding: 16px;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.stats-summary h4 {
  margin: 0 0 12px 0;
  color: white;
  font-size: 14px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.stat-item {
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
  font-size: 12px;
}

.stat-item:last-child {
  margin-bottom: 0;
}

.stat-item span:first-child {
  color: rgba(255, 255, 255, 0.7);
  font-weight: 500;
}

.stat-item span:last-child {
  color: white;
  font-weight: 600;
}

.images-section {
  background: rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.2);
  margin-top: 20px;
}

.images-section h3 {
  margin-top: 0;
  margin-bottom: 20px;
  color: white;
  font-size: 18px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.images-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 20px;
}

.image-item {
  text-align: center;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  padding: 16px;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.image-item h4 {
  margin: 0 0 12px 0;
  color: white;
  font-size: 14px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.image-item img {
  width: 100%;
  height: 160px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #ddd;
  transition: transform 0.2s ease;
}

.image-item img:hover {
  transform: scale(1.02);
}

/* New styles for images above chart */
.images-section-above {
  width: 320px; /* Match config panel width */
  background: rgba(255, 255, 255, 0.1);
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 4px 6px rgba(0, 0, 0, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.2);
  flex-shrink: 0;
  transition: opacity 0.3s ease;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
}

.images-section-above h3 {
  margin-top: 0;
  margin-bottom: 20px;
  color: white;
  font-size: 18px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.images-grid-small {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 16px;
  width: 100%;
}

.image-item-small {
  text-align: center;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 8px;
  padding: 12px;
  border: 1px solid rgba(255, 255, 255, 0.2);
}

.image-item-small h4 {
  margin: 0 0 12px 0;
  color: white;
  font-size: 12px;
  font-weight: 600;
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.5);
}

.image-item-small img {
  width: 100%;
  height: 160px;
  object-fit: cover;
  border-radius: 6px;
  border: 1px solid #ddd;
  transition: transform 0.2s ease;
}

.image-item-small img:hover {
  transform: scale(1.02);
}

/* Responsive Design */
@media (max-width: 1200px) {
  .timeline-content {
    flex-direction: column;
  }
  
  .chart-and-config {
    flex-direction: column;
  }
  
  .chart-container {
    height: 300px;
  }
  
  .config-panel {
    width: 100%;
  }
  
  .images-section-above {
    width: 100%;
  }
}

@media (max-width: 768px) {
  .timeline-header h2 {
    font-size: 18px;
  }
  
  .timeline-header p {
    font-size: 12px;
  }
  
  .config-panel h3 {
    font-size: 16px;
  }
  
  .config-group label {
    font-size: 12px;
  }
  
  .checkbox-group-two-columns {
    flex-direction: column;
    gap: 12px;
  }
  
  .checkbox-column {
    gap: 8px;
  }
  
  .images-grid-small {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  
  .image-item-small img {
    height: 120px;
  }
}

@media (max-width: 480px) {
  .timeline-content {
    gap: 12px;
  }
  
  .config-panel {
    padding: 12px;
  }
  
  .chart-container {
    height: 250px;
    padding: 12px;
  }
  
  .images-grid {
    grid-template-columns: 1fr;
    gap: 12px;
  }
  
  .date-range {
    flex-direction: column;
    gap: 8px;
  }
  
  .date-range input {
    width: 100%;
  }
}

.chart-container {
  position: relative;
}

.chart-thumbnail {
  position: absolute;
  width: 40px;
  height: 40px;
  border: 2px solid #4ade80;
  border-radius: 4px;
  overflow: hidden;
  background: white;
  z-index: 10;
  cursor: pointer;
  transition: transform 0.2s ease;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}

.chart-thumbnail:hover {
  transform: scale(1.2);
  z-index: 11;
}

.chart-thumbnail img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.chart-thumbnail.no-image {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #666;
  font-size: 10px;
  background: #f5f5f5;
}
</style>