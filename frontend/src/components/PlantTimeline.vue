<template>
  <div class="plant-timeline">
    <div class="timeline-header">
      <div class="header-content">
        <div>
          <h2>Plant Timeline Analysis</h2>
          <p>{{ plantId.label }} - {{ species }}</p>
        </div>
        <div class="header-buttons">
          <button 
            v-if="vegetationData || textureData" 
            @click="refreshData" 
            :disabled="isLoadingTimeline"
            class="refresh-btn"
            title="Refresh timeline data"
          >
            <span v-if="isLoadingTimeline" class="loading-spinner small"></span>
            <span v-else>↻</span>
          </button>
          <button 
            v-if="(vegetationData || textureData) && hasImages" 
            @click="toggleImages" 
            class="images-btn"
            :class="{ 'active': showImages }"
            title="Toggle images display"
          >
            📷
          </button>
        </div>
      </div>
    </div>

    <div class="timeline-content">
      <!-- Images Display (above chart when toggled) -->
      <div v-if="showImages && selectedImages.length > 0" class="images-section-above">
        <h3>Timeline Images</h3>
        <div class="images-grid-small">
          <div v-for="image in selectedImages" :key="image.date" class="image-item-small">
            <h4>{{ formatDate(image.date) }}</h4>
            <img :src="image.url" :alt="`Image for ${image.date}`" @error="handleImageError" />
          </div>
        </div>
      </div>
      
      <!-- Chart and Configuration Container -->
      <div class="chart-and-config">
        <!-- Chart Container -->
        <div class="chart-container">
          <div v-if="isLoadingTimeline" class="loading-overlay">
            <div class="loading-spinner"></div>
            <p>Loading timeline data...</p>
          </div>
          <div v-else-if="!vegetationData && !textureData" class="no-data-overlay">
            <p>No timeline data available</p>
            <button @click="refreshData" class="retry-btn">Retry</button>
          </div>
          <canvas v-else ref="timelineChart" width="800" height="400"></canvas>
        </div>
        
        <!-- Configuration Panel -->
        <div class="config-panel" :class="{ 'disabled': isLoadingTimeline || (!vegetationData && !textureData) }">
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
          
          <div class="config-group">
            <label>Specific Feature:</label>
            <select v-model="selectedFeature" :disabled="!selectedFeatureType" @change="onFeatureChange">
              <option value="">Select Feature</option>
              <option v-for="feature in availableFeatures" :key="feature" :value="feature">
                {{ feature }}
              </option>
            </select>
          </div>
          
          <!-- Texture Band and Type Selection (for texture features) -->
          <div v-if="selectedFeatureType === 'texture'" class="config-group">
            <label>Texture Band:</label>
            <select v-model="selectedTextureBand" @change="updateTextureFeatures">
              <option value="">Select Band</option>
              <option value="color">Color</option>
              <option value="green">Green</option>
              <option value="nir">NIR</option>
              <option value="pca">PCA</option>
              <option value="red_edge">Red Edge</option>
              <option value="red">Red</option>
            </select>
          </div>
          
          <div v-if="selectedFeatureType === 'texture' && selectedTextureBand" class="config-group">
            <label>Texture Type:</label>
            <select v-model="selectedTextureType" @change="onFeatureChange">
              <option value="">Select Type</option>
              <option v-for="type in availableTextureTypes" :key="type" :value="type">
                {{ type }}
              </option>
            </select>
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
          
          <!-- Display Options -->
          <div class="config-group">
            <label>Display Options:</label>
            <div class="checkbox-group-two-columns">
              <div class="checkbox-column">
                <label>
                  <input type="checkbox" v-model="showThumbnails" @change="updateChart" />
                  Show Thumbnails
                </label>
              </div>
            </div>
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
import { getVegetationTimeline, getTextureTimeline } from '@/api.js';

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
      isLoadingTimeline: false,
      selectedFeatureType: 'vegetation',
      selectedFeature: 'NDVI',
      selectedTextureBand: 'color',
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
      startDate: '',
      endDate: '',
      vegIndexList: [
        'ARI','ARI2','AVI','CCCI','CIgreen','CIRE','CVI','DSWI4','DVI',
        'EVI2','ExR','GEMI','GNDVI','GOSAVI','GRNDVI','GRVI','GSAVI',
        'IPVI','LCI','MCARI','MCARI1','MCARI2','MGRVI','MSAVI','MSR',
        'MTVI1','MTVI2','NDRE','NDVI','NDWI','NGRDI','NLI','OSAVI',
        'PVI','RDVI','RI','RRI1','SIPI2','SR','TCARI','TCARIOSAVI',
        'TNDVI','TSAVI','WDVI'
      ],
      availableTextureTypes: [],
      currentData: [],
      showThumbnails: false,
      thumbnailImages: []
    };
  },
  
  computed: {

    availableFeatures() {
      if(this.selectedFeatureType === 'vegetation') {
        return this.vegIndexList;
      } 
      // else if(this.selectedFeatureType === 'texture') {
      //   return this.textureFeatureList;
      // } else if(this.selectedFeatureType === 'morphology') {
      //   return this.morphologyFeatureList;
      // }
       else {
        return [];
      }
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
      const vegDates = this.vegetationData?.map(v => v.date) || [];
      const textureDates = this.textureData?.map(t => t.date) || [];
      return [...new Set([...vegDates, ...textureDates])].sort();
    },

    hasImages() {
      return this.currentData.some(d => d.image_key);
    }
  },
  
  watch: {
    vegetationData: {
      handler(newData) {
        console.log('PlantTimeline: vegetationData changed:', newData);
        if (newData) {
          this.initializeDates();
          this.updateAvailableFeatures();
          
          // Initialize chart if it doesn't exist yet
          if (!this.chart) {
            this.$nextTick(() => {
              this.initializeChart();
            });
          }
          
          // Auto-select first available feature if none selected
          if (!this.selectedFeatureType && this.availableFeatures.length > 0) {
            this.selectedFeatureType = 'vegetation';
            this.selectedFeature = 'NDVI';
            this.updateChart();
          } else if (this.chart) {
            this.updateChart();
          }
        }
      },
      immediate: true
    },
    
    textureData: {
      handler(newData) {
        console.log('PlantTimeline: textureData changed:', newData);
        if (newData) {
          this.initializeDates();
          this.updateAvailableFeatures();
          
          if (this.chart) {
            this.updateChart();
          }
        }
      },
      immediate: true
    }
  },
  
  mounted() {
    // Load timeline data when component is mounted
    this.loadTimelineData();
    this.updateChart();
  },
  
  // Use activated hook for when component becomes visible (useful for tab switching)
  activated() {
    // If no data is loaded yet, load it
    if ((!this.vegetationData && !this.textureData) && !this.isLoadingTimeline) {
      this.loadTimelineData();
    }
  },
  
  beforeUnmount() {
    if (this.chart) {
      this.chart.destroy();
    }
  },
  
  methods: {
    async loadTimelineData() {
      if (this.isLoadingTimeline) return;
      
      this.isLoadingTimeline = true;
      
      try {
        console.log('Loading timeline data for:', this.species, this.plantId.value);
        
        // Load vegetation data for the selected feature
        if (this.selectedFeatureType === 'vegetation' && this.selectedFeature) {
          const vegResponse = await getVegetationTimeline(this.species, this.plantId.value, this.selectedFeature);
          this.vegetationData = vegResponse;
          console.log('Vegetation data loaded:', vegResponse);
        }
        
        // Load texture data for the selected band and type
        if (this.selectedFeatureType === 'texture' && this.selectedTextureBand && this.selectedTextureType) {
          const textureResponse = await getTextureTimeline(this.species, this.plantId.value, this.selectedTextureBand, this.selectedTextureType);
          this.textureData = textureResponse;
          console.log('Texture data loaded:', textureResponse);
        }
        
        
      } catch (error) {
        console.error('Error loading timeline data:', error);
      } finally {
        this.isLoadingTimeline = false;
      }
    },
    
    refreshData() {
      this.loadTimelineData(); // Reload data
    },
    
    initializeChart() {
      if (!this.$refs.timelineChart) {
        console.warn('Canvas element not found, chart initialization skipped');
        return;
      }
      
      const ctx = this.$refs.timelineChart.getContext('2d');
      
      // Register custom plugin for thumbnail rendering
      Chart.register({
        id: 'thumbnailPlugin',
        beforeDraw: (chart) => {
          if (!this.showThumbnails || !this.currentData.length) return;
          
          const ctx = chart.ctx;
          const dataWithImages = this.currentData.filter(d => d.image_key);
          
          dataWithImages.forEach((dataPoint) => {
            const datasetIndex = 0; // Use first dataset for positioning
            const dataIndex = this.currentData.findIndex(d => d.date === dataPoint.date);
            
            if (dataIndex === -1) return;
            
            const meta = chart.getDatasetMeta(datasetIndex);
            const point = meta.data[dataIndex];
            
            if (!point) return;
            
            // Create image element
            const img = new Image();
            img.onload = () => {
              const thumbnailSize = 40;
              const x = point.x;
              const y = point.y - thumbnailSize - 10; // Position above point
              
              // Draw thumbnail background
              ctx.save();
              ctx.fillStyle = 'rgba(255, 255, 255, 0.9)';
              ctx.fillRect(x - thumbnailSize/2, y, thumbnailSize, thumbnailSize);
              
              // Draw image
              ctx.drawImage(img, x - thumbnailSize/2, y, thumbnailSize, thumbnailSize);
              
              // Draw border
              ctx.strokeStyle = '#4ade80';
              ctx.lineWidth = 2;
              ctx.strokeRect(x - thumbnailSize/2, y, thumbnailSize, thumbnailSize);
              
              ctx.restore();
            };
            img.src = dataPoint.image_key;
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
    },
    
    initializeDates() {
      const vegDates = this.vegetationData?.map(v => v.date) || [];
      const textureDates = this.textureData?.map(t => t.date) || [];
      
      const allDates = [...new Set([...vegDates, ...textureDates])].sort();
      
      if (allDates.length > 0) {
        this.startDate = allDates[0];
        this.endDate = allDates[allDates.length - 1];
      }
    },
    
    toggleImages() {
      this.showImages = !this.showImages;
    },
    
    updateAvailableFeatures() {
      if (this.selectedFeatureType === 'vegetation') {
        // For vegetation, we use the predefined list since we load data per index
        this.availableFeatures = this.vegIndexList;
      } else if (this.selectedFeatureType === 'texture') {
        // For texture, we need to determine available bands
        // This could be enhanced to load available bands from the API
        this.availableFeatures = ['color', 'green', 'nir', 'pca', 'red_edge', 'red'];
      } else {
        this.availableFeatures = [];
      }
    },
    
    updateTextureFeatures() {
      if (!this.selectedTextureBand) {
        this.availableTextureTypes = [];
        return;
      }
      
      // Predefined texture types - this could be enhanced to load from API
      this.availableTextureTypes = ['orig', 'lbp', 'hog', 'lac1', 'lac2', 'lac3'];
      this.selectedTextureType = '';
      
      // Load data when texture band changes
      if (this.selectedFeatureType === 'texture') {
        this.loadTimelineData();
      }
    },
    
    onFeatureTypeChange() {
      this.selectedFeature = '';
      this.selectedTextureBand = '';
      this.selectedTextureType = '';
      this.updateAvailableFeatures();
      this.loadTimelineData(); // Load new data when feature type changes
    },
    
    onFeatureChange() {
      this.loadTimelineData(); // Load new data when feature changes
    },
    
    updateChart() {
      if (!this.chart) return;
      
      this.loading = true;
      
      try {
        const data = this.getChartData();
        
        this.chart.data.labels = data.labels;
        this.chart.data.datasets = data.datasets;
        
        // Update chart title
        this.chart.options.plugins.title.text = this.getChartTitle();
        
        this.chart.update('active');
        if (this.showThumbnails) {
          this.createThumbnailElements();
        }
      } catch (error) {
        console.error('Error updating chart:', error);
      } finally {
        this.loading = false;
      }
    },
    
    getChartData() {
      let timelineData = [];
      
      if (this.selectedFeatureType === 'vegetation') {
        if (!this.selectedFeature || !this.vegetationData) return { labels: [], datasets: [] };
        timelineData = this.vegetationData.filter(v => this.isDateInRange(v.date));
      } else if (this.selectedFeatureType === 'texture') {
        if (!this.selectedTextureBand || !this.selectedTextureType || !this.textureData) return { labels: [], datasets: [] };
        timelineData = this.textureData.filter(t => this.isDateInRange(t.date));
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

    createThumbnailElements() {
      if (!this.showThumbnails || !this.chart || !this.currentData.length) return;
      
      const dataWithImages = this.currentData.filter(d => d.image_key);
      const container = this.$refs.timelineChart.parentElement;
      
      // Remove existing thumbnails
      const existingThumbnails = container.querySelectorAll('.chart-thumbnail');
      existingThumbnails.forEach(el => el.remove());
      
      dataWithImages.forEach((dataPoint) => {
        const datasetIndex = 0;
        const dataIndex = this.currentData.findIndex(d => d.date === dataPoint.date);
        
        if (dataIndex === -1) return;
        
        const meta = this.chart.getDatasetMeta(datasetIndex);
        const point = meta.data[dataIndex];
        
        if (!point) return;
        
        // Create thumbnail element
        const thumbnail = document.createElement('div');
        thumbnail.className = 'chart-thumbnail';
        thumbnail.style.cssText = `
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
        `;
        
        thumbnail.style.left = `${point.x - 20}px`;
        thumbnail.style.top = `${point.y - 50}px`;
        
        // Create image element
        const img = document.createElement('img');
        img.src = dataPoint.image_key;
        img.style.cssText = `
          width: 100%;
          height: 100%;
          object-fit: cover;
        `;
        
        img.onerror = () => {
          thumbnail.innerHTML = '<div style="display: flex; align-items: center; justify-content: center; height: 100%; color: #666; font-size: 10px;">No Image</div>';
        };
        
        thumbnail.appendChild(img);
        container.appendChild(thumbnail);
        
        // Add hover effect
        thumbnail.addEventListener('mouseenter', () => {
          thumbnail.style.transform = 'scale(1.2)';
        });
        
        thumbnail.addEventListener('mouseleave', () => {
          thumbnail.style.transform = 'scale(1)';
        });
        
        // Add click handler to show full image
        thumbnail.addEventListener('click', () => {
          this.showFullImage(dataPoint.image_key, dataPoint.date);
        });
      });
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
  background: rgba(255, 255, 255, 0.1);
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

.retry-btn {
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

.retry-btn:hover {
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
