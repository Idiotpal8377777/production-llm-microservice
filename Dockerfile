Dockerfile
##1 
FROM python:3.12-slim

##2
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# 3. Set the working directory inside the container
WORKDIR /app

##4 copying only requirements.txt to optimise docker cache 
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt 

##5 copying the rest of the code after dependencies are installed 
COPY app/ ./app/

##6 Define the port that the container will listen on
EXPOSE 8000 


##7 start the uvicorn server bound to 0.0.0.0 at port 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

